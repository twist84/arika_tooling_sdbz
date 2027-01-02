//! Reads and runs the `.spt` scripts of the EU beta's scenes. A script is
//! five-byte tokens: numbers, strings, functions, variables and signs. What
//! was compiled looks like C; `Program` turns it back into statements, and
//! `Machine` runs them a frame at a time (0x2DF2D0), asking what is outside
//! of it to do the functions.
use std::collections::BTreeMap;

pub const NUMBER: u8 = 0;
pub const STRING: u8 = 1;
pub const FUNCTION: u8 = 2;
pub const VARIABLE: u8 = 3;
pub const SIGN: u8 = 4;
/// Functions that belong to the language (0x2F9CF0 makes them in this order).
pub const FLOAT: u32 = 0;
pub const TEXT: u32 = 2;
pub const ONCE: u32 = 6;
pub const BEGIN: u32 = 7;
pub const UPDATE: u32 = 8;
pub const END: u32 = 9;
pub const RETURN: u32 = 10;
pub const IF: u32 = 12;
pub const ELSE: u32 = 13;
pub const ELSE_IF: u32 = 14;
pub const END_IF: u32 = 15;
pub const TRUE: u32 = 18;
pub const FALSE: u32 = 19;
const SECTIONS: [(u32, &str); 4] = [
    (ONCE, "once"),
    (BEGIN, "begin"),
    (UPDATE, "update"),
    (END, "end"),
];
const COMPARES: [&str; 6] = ["==", "!=", "<=", ">=", "<", ">"];

#[derive(Clone, Debug, PartialEq)]
pub enum Token {
    Number(f64),
    Text(String),
    Function(u32),
    Variable(u32),
    Sign(String),
}

fn word(script: &[u8], at: usize) -> Result<u32, String> {
    script
        .get(at..at + 4)
        .map(|bytes| u32::from_le_bytes(bytes.try_into().unwrap_or_default()))
        .ok_or_else(|| "the scene script ends too early".to_string())
}

fn latin1(bytes: &[u8]) -> String {
    bytes.iter().map(|&byte| byte as char).collect()
}

/// Everything after the header of 28 bytes.
pub fn tokens(script: &[u8]) -> Result<Vec<Token>, String> {
    let (mut at, mut out) = (28, Vec::new());
    while at < script.len() {
        let (kind, value) = (script[at], word(script, at + 1)?);
        at += 5;
        out.push(match kind {
            NUMBER => Token::Number(f32::from_bits(value) as f64),
            STRING => {
                let text = latin1(
                    script
                        .get(at..at + value as usize)
                        .unwrap_or(&script[at.min(script.len())..]),
                );
                at += value as usize + 1;
                Token::Text(text)
            }
            FUNCTION => {
                // Where to go on follows it.
                at += (value >> 16) as usize;
                Token::Function(value & 0xFFFF)
            }
            VARIABLE => Token::Variable(value),
            SIGN => {
                let bytes = value.to_le_bytes();
                let end = bytes
                    .iter()
                    .rposition(|&byte| byte != 0)
                    .map_or(0, |last| last + 1);
                let sign = latin1(&bytes[..end]);
                Token::Sign(if sign.starts_with('=') && sign != "==" {
                    sign.chars().rev().collect()
                } else {
                    sign
                })
            }
            _ => return Err(format!("unknown token {kind} in a scene script")),
        });
    }
    Ok(out)
}

/// A value as it is written.
#[derive(Clone, Debug, PartialEq)]
pub enum Expr {
    Number(f64),
    Text(String),
    Variable(u32),
    Call(u32, Vec<Expr>),
    /// A sign between two.
    Both(String, Box<Expr>, Box<Expr>),
}

#[derive(Clone, Debug, PartialEq)]
pub enum Statement {
    Set(u32, Expr),
    Call(u32, Vec<Expr>),
    /// The branches, each with its condition but the last maybe.
    If(Vec<(Option<Expr>, Vec<Statement>)>),
    Return,
}

/// The statements of each section, and the variables.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Program {
    pub variables: Vec<u32>,
    pub sections: BTreeMap<&'static str, Vec<Statement>>,
}

struct Reader {
    tokens: Vec<Token>,
    at: usize,
}

fn show(token: Option<&Token>) -> String {
    match token {
        None => "None".into(),
        Some(Token::Number(value)) => format!("{value:?}"),
        Some(Token::Text(value) | Token::Sign(value)) => format!("'{value}'"),
        Some(Token::Function(value) | Token::Variable(value)) => value.to_string(),
    }
}

impl Reader {
    fn peek(&self) -> Option<&Token> {
        self.tokens.get(self.at)
    }

    fn unexpected(&self) -> String {
        format!("unexpected {} at token {}", show(self.peek()), self.at)
    }

    fn function(&mut self) -> Result<u32, String> {
        match self.peek() {
            Some(&Token::Function(value)) => {
                self.at += 1;
                Ok(value)
            }
            _ => Err(self.unexpected()),
        }
    }

    fn variable(&mut self) -> Result<u32, String> {
        match self.peek() {
            Some(&Token::Variable(value)) => {
                self.at += 1;
                Ok(value)
            }
            _ => Err(self.unexpected()),
        }
    }

    fn take_sign(&mut self) -> Result<String, String> {
        match self.peek() {
            Some(Token::Sign(value)) => {
                let value = value.clone();
                self.at += 1;
                Ok(value)
            }
            _ => Err(self.unexpected()),
        }
    }

    fn sign(&mut self, wanted: &str) -> Result<(), String> {
        if self.take_sign()? != wanted {
            return Err(format!("expected {wanted} before token {}", self.at));
        }
        Ok(())
    }

    fn is(&self, signs: &[&str]) -> bool {
        matches!(self.peek(), Some(Token::Sign(value)) if signs.contains(&value.as_str()))
    }

    /// Up to a brace or the next section.
    fn statements(&mut self) -> Result<Vec<Statement>, String> {
        let mut out = Vec::new();
        loop {
            match self.peek().cloned() {
                None => return Ok(out),
                _ if self.is(&["}"]) => return Ok(out),
                Some(Token::Function(value)) if SECTIONS.iter().any(|(one, _)| *one == value) => {
                    return Ok(out)
                }
                Some(Token::Variable(value)) => {
                    self.at += 1;
                    self.sign("=")?;
                    out.push(Statement::Set(value, self.sum()?));
                }
                Some(Token::Function(RETURN)) => {
                    self.at += 1;
                    out.push(Statement::Return);
                }
                Some(Token::Function(IF)) => out.push(self.choice()?),
                _ => {
                    let (function, values) = self.call()?;
                    out.push(Statement::Call(function, values));
                }
            }
        }
    }

    fn choice(&mut self) -> Result<Statement, String> {
        let mut branches = Vec::new();
        loop {
            let how = self.function()?;
            if how == END_IF {
                return Ok(Statement::If(branches));
            }
            let mut condition = None;
            if how != ELSE {
                self.sign("(")?;
                condition = Some(self.condition()?);
                self.sign(")")?;
            }
            self.sign("{")?;
            branches.push((condition, self.statements()?));
            self.sign("}")?;
        }
    }

    fn call(&mut self) -> Result<(u32, Vec<Expr>), String> {
        let (function, mut values) = (self.function()?, Vec::new());
        self.sign("(")?;
        while !self.is(&[")"]) {
            values.push(self.sum()?);
            if self.is(&[","]) {
                self.at += 1;
            }
        }
        self.sign(")")?;
        Ok((function, values))
    }

    fn both(
        &mut self,
        signs: &[&str],
        out: Expr,
        next: fn(&mut Self) -> Result<Expr, String>,
        again: bool,
    ) -> Result<Expr, String> {
        let mut out = out;
        while self.is(signs) {
            let sign = self.take_sign()?;
            out = Expr::Both(sign, Box::new(out), Box::new(next(self)?));
            if !again {
                break;
            }
        }
        Ok(out)
    }

    fn condition(&mut self) -> Result<Expr, String> {
        let out = self.compared()?;
        self.both(&["&", "|"], out, Self::compared, true)
    }

    fn compared(&mut self) -> Result<Expr, String> {
        let out = self.sum()?;
        self.both(&COMPARES, out, Self::sum, false)
    }

    fn sum(&mut self) -> Result<Expr, String> {
        let out = self.product()?;
        self.both(&["+", "-"], out, Self::product, true)
    }

    fn product(&mut self) -> Result<Expr, String> {
        let out = self.value()?;
        self.both(&["*", "/"], out, Self::value, true)
    }

    fn value(&mut self) -> Result<Expr, String> {
        if self.is(&["-"]) {
            self.at += 1;
            return Ok(Expr::Both(
                "*".into(),
                Box::new(Expr::Number(-1.0)),
                Box::new(self.value()?),
            ));
        }
        if self.is(&["("]) {
            self.at += 1;
            let out = self.sum()?;
            self.sign(")")?;
            return Ok(out);
        }
        let out = match self.peek().cloned() {
            Some(Token::Function(value @ (TRUE | FALSE))) => {
                Expr::Number(if value == TRUE { 1.0 } else { 0.0 })
            }
            Some(Token::Function(_)) => {
                let (function, values) = self.call()?;
                return Ok(Expr::Call(function, values));
            }
            Some(Token::Number(value)) => Expr::Number(value),
            Some(Token::Text(value)) => Expr::Text(value),
            Some(Token::Variable(value)) => Expr::Variable(value),
            _ => return Err(format!("no value at token {}", self.at)),
        };
        self.at += 1;
        Ok(out)
    }
}

impl Program {
    pub fn new(script: &[u8]) -> Result<Self, String> {
        let mut reader = Reader {
            tokens: tokens(script)?,
            at: 0,
        };
        let mut out = Program {
            variables: Vec::new(),
            sections: SECTIONS
                .iter()
                .map(|(_, name)| (*name, Vec::new()))
                .collect(),
        };
        while matches!(reader.peek(), Some(Token::Function(FLOAT | TEXT))) {
            reader.at += 1;
            out.variables.push(reader.variable()?);
        }
        while reader.at < reader.tokens.len() {
            let function = reader.function()?;
            let Some((_, name)) = SECTIONS.iter().find(|(one, _)| *one == function) else {
                return Err("a scene script begins no section".into());
            };
            reader.sign(":")?;
            out.sections.insert(name, reader.statements()?);
        }
        Ok(out)
    }
}

/// A value while it runs, as Python would have it.
#[derive(Clone, Debug, PartialEq)]
pub enum Value {
    Number(f64),
    Bool(bool),
    Text(String),
    Nothing,
}

impl Value {
    pub fn truth(&self) -> bool {
        match self {
            Value::Number(value) => *value != 0.0,
            Value::Bool(value) => *value,
            Value::Text(value) => !value.is_empty(),
            Value::Nothing => false,
        }
    }

    fn number(&self) -> Option<f64> {
        match self {
            Value::Number(value) => Some(*value),
            Value::Bool(value) => Some(*value as i64 as f64),
            _ => None,
        }
    }

    fn kind(&self) -> &'static str {
        match self {
            Value::Number(_) => "float",
            Value::Bool(_) => "bool",
            Value::Text(_) => "str",
            Value::Nothing => "NoneType",
        }
    }
}

/// Why it stopped: a value of the wrong kind, or something outside failed.
#[derive(Clone, Debug, PartialEq)]
pub enum Stop {
    Kind(String),
    Outside,
}

fn wrong(sign: &str, a: &Value, b: &Value) -> Stop {
    Stop::Kind(format!(
        "unsupported operand type(s) for {sign}: '{}' and '{}'",
        a.kind(),
        b.kind()
    ))
}

/// What a sign makes of two values.
pub fn both(sign: &str, a: Value, b: Value) -> Result<Value, Stop> {
    let numbers = a.number().zip(b.number());
    Ok(match sign {
        "==" | "!=" => {
            let same = match (&a, &b, numbers) {
                (_, _, Some((x, y))) => x == y,
                (Value::Text(x), Value::Text(y), _) => x == y,
                (Value::Nothing, Value::Nothing, _) => true,
                _ => false,
            };
            Value::Bool(same == (sign == "=="))
        }
        "<=" | ">=" | "<" | ">" => {
            let order = match (&a, &b, numbers) {
                (_, _, Some((x, y))) => x.partial_cmp(&y),
                (Value::Text(x), Value::Text(y), _) => Some(x.cmp(y)),
                _ => {
                    return Err(Stop::Kind(format!(
                        "'{sign}' not supported between instances of '{}' and '{}'",
                        a.kind(),
                        b.kind()
                    )))
                }
            };
            use std::cmp::Ordering::*;
            Value::Bool(match (sign, order) {
                (_, None) => false,
                ("<=", Some(one)) => one != Greater,
                (">=", Some(one)) => one != Less,
                ("<", Some(one)) => one == Less,
                (_, Some(one)) => one == Greater,
            })
        }
        "&" => Value::Bool(a.truth() && b.truth()),
        "|" => Value::Bool(a.truth() || b.truth()),
        "/" if !b.truth() => a,
        "+" => match (&a, &b, numbers) {
            (_, _, Some((x, y))) => Value::Number(x + y),
            (Value::Text(x), Value::Text(y), _) => Value::Text(format!("{x}{y}")),
            _ => return Err(wrong(sign, &a, &b)),
        },
        "-" | "*" | "/" => match numbers {
            Some((x, y)) => Value::Number(match sign {
                "-" => x - y,
                "*" => x * y,
                _ => x / y,
            }),
            None => return Err(wrong(sign, &a, &b)),
        },
        _ => return Err(Stop::Kind(format!("no sign {sign}"))),
    })
}

/// What is outside of the script: the functions it calls.
pub trait Outside {
    fn call(&mut self, function: u32, values: Vec<Value>) -> Result<Value, Stop>;
}

#[derive(Clone, Debug, PartialEq)]
pub struct Machine {
    pub program: Program,
    /// Of each variable, in their order.
    pub values: Vec<(u32, Value)>,
    /// Begins, goes on, is over.
    pub phase: u8,
}

impl Machine {
    pub fn new(program: Program) -> Self {
        let mut values: Vec<(u32, Value)> = Vec::new();
        for &one in &program.variables {
            if !values.iter().any(|(key, _)| *key == one) {
                values.push((one, Value::Number(0.0)));
            }
        }
        Machine {
            program,
            values,
            phase: 0,
        }
    }

    fn section(&self, name: &str) -> Vec<Statement> {
        self.program.sections.get(name).cloned().unwrap_or_default()
    }

    /// One frame; true once it is over (0x2DF2D0). The update goes on as
    /// long as it returns; reaching its end ends it.
    pub fn step<O: Outside>(&mut self, outside: &mut O) -> Result<bool, Stop> {
        if self.phase == 0 {
            self.run(&self.section("once"), outside)?;
            self.run(&self.section("begin"), outside)?;
            self.phase = 1;
        }
        if self.phase == 1 && !self.run(&self.section("update"), outside)? {
            self.run(&self.section("end"), outside)?;
            self.phase = 2;
        }
        Ok(self.phase == 2)
    }

    /// End it at once, with what it does then.
    pub fn stop<O: Outside>(&mut self, outside: &mut O) -> Result<(), Stop> {
        if self.phase == 1 {
            self.run(&self.section("end"), outside)?;
        }
        self.phase = 2;
        Ok(())
    }

    /// True when it returned.
    fn run<O: Outside>(&mut self, statements: &[Statement], outside: &mut O) -> Result<bool, Stop> {
        for statement in statements {
            match statement {
                Statement::Return => return Ok(true),
                Statement::Set(variable, value) => {
                    let value = self.value(value, outside)?;
                    match self.values.iter_mut().find(|(key, _)| key == variable) {
                        Some(one) => one.1 = value,
                        None => self.values.push((*variable, value)),
                    }
                }
                Statement::Call(function, values) => {
                    self.call(*function, values, outside)?;
                }
                Statement::If(branches) => {
                    let mut body: &[Statement] = &[];
                    for (condition, statements) in branches {
                        let chosen = match condition {
                            None => true,
                            Some(condition) => self.value(condition, outside)?.truth(),
                        };
                        if chosen {
                            body = statements;
                            break;
                        }
                    }
                    if self.run(body, outside)? {
                        return Ok(true);
                    }
                }
            }
        }
        Ok(false)
    }

    fn call<O: Outside>(
        &mut self,
        function: u32,
        values: &[Expr],
        outside: &mut O,
    ) -> Result<Value, Stop> {
        let values = values
            .iter()
            .map(|one| self.value(one, outside))
            .collect::<Result<Vec<_>, _>>()?;
        outside.call(function, values)
    }

    fn value<O: Outside>(&mut self, value: &Expr, outside: &mut O) -> Result<Value, Stop> {
        Ok(match value {
            Expr::Number(value) => Value::Number(*value),
            Expr::Text(value) => Value::Text(value.clone()),
            Expr::Variable(key) => match self.values.iter().find(|(one, _)| one == key) {
                Some((_, value)) => value.clone(),
                None => return Err(Stop::Kind(format!("no variable {key}"))),
            },
            Expr::Call(function, values) => self.call(*function, values, outside)?,
            Expr::Both(sign, a, b) => {
                let (a, b) = (self.value(a, outside)?, self.value(b, outside)?);
                both(sign, a, b)?
            }
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn token(kind: u8, value: u32) -> Vec<u8> {
        let mut out = vec![kind];
        out.extend(value.to_le_bytes());
        out
    }

    fn sign(text: &str) -> Vec<u8> {
        let mut bytes = [0u8; 4];
        bytes[..text.len()].copy_from_slice(text.as_bytes());
        token(SIGN, u32::from_le_bytes(bytes))
    }

    struct Said(Vec<(u32, Vec<Value>)>);

    impl Outside for Said {
        fn call(&mut self, function: u32, values: Vec<Value>) -> Result<Value, Stop> {
            self.0.push((function, values));
            Ok(Value::Nothing)
        }
    }

    #[test]
    fn it_goes_on_while_it_returns() {
        // float v; update: v = v + 1; if (v < 3) { return } end: call 0x4B(7)
        let mut script = vec![0u8; 28];
        for part in [
            token(FUNCTION, FLOAT),
            token(VARIABLE, 0),
            token(FUNCTION, UPDATE),
            sign(":"),
            token(VARIABLE, 0),
            sign("="),
            token(VARIABLE, 0),
            sign("+"),
            token(NUMBER, 1f32.to_bits()),
            token(FUNCTION, IF),
            sign("("),
            token(VARIABLE, 0),
            sign("<"),
            token(NUMBER, 3f32.to_bits()),
            sign(")"),
            sign("{"),
            token(FUNCTION, RETURN),
            sign("}"),
            token(FUNCTION, END_IF),
            token(FUNCTION, END),
            sign(":"),
            token(FUNCTION, 0x4B),
            sign("("),
            token(NUMBER, 7f32.to_bits()),
            sign(")"),
        ] {
            script.extend(part);
        }
        let mut machine = Machine::new(Program::new(&script).unwrap());
        let mut said = Said(Vec::new());
        let over: Vec<bool> = (0..4).map(|_| machine.step(&mut said).unwrap()).collect();
        assert_eq!(over, [false, false, true, true]);
        assert_eq!(said.0, [(0x4B, vec![Value::Number(7.0)])]);
        assert_eq!(machine.values, [(0, Value::Number(3.0))]);
    }

    #[test]
    fn values_mix_as_in_python() {
        assert_eq!(
            both("==", Value::Bool(true), Value::Number(1.0)),
            Ok(Value::Bool(true))
        );
        assert_eq!(
            both("!=", Value::Text("M".into()), Value::Number(1.0)),
            Ok(Value::Bool(true))
        );
        assert_eq!(
            both("/", Value::Number(3.0), Value::Number(0.0)),
            Ok(Value::Number(3.0))
        );
        assert!(both("<", Value::Text("M".into()), Value::Number(1.0)).is_err());
        assert!(Program::new(&[&[0u8; 28][..], &token(9, 0)].concat()).is_err());
    }
}
