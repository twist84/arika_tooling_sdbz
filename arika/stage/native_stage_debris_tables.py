"""EU-beta break debris: piece names, counts, speeds and spins by effect class.

Covers the families that arika_native_stage_debris_motion and
arika_native_stage_debris_objects model. The wall families keep their tables in arika_native_stage_break_effects, which also
checks this module against the exact ELF.
"""

# class: (piece names by slot, values returned by vtable slots +0x3C and +0x40)
PIECES = {
    # large_box
    'CStg10BoxL00Func': (
        '_1bhe01 _1bhe02 _1bhe03 _1bhe04 _1bhe05 _1bhe06 _1bhe07 _1bhe00',
        (8, 7)),
    'CStg10BoxL01Func': (
        '_1bme01 _1bme02 _1bme03 _1bme04 _1bme05 _1bme06 _1bme07 _1bme00',
        (8, 7)),
    'CStg10BoxL02Func': (
        '_1bte01 _1bte02 _1bte03 _1bte04 _1bte05 _1bte06 _1bte07 _1bte00',
        (8, 7)),
    'CStg10BoxL03Func': (
        '_1che02 _1che03 _1che06 _1che05 _1che04 _1che00 _1che01 _1che00',
        (7, 5)),
    'CStg10BoxL04Func': (
        '_1cme02 _1cme03 _1cme06 _1cme05 _1cme04 _1cme00 _1cme01 _1cme00',
        (7, 5)),
    'CStg10BoxL05Func': (
        '_1cte02 _1cte03 _1cte06 _1cte05 _1cte04 _1cte00 _1cte01 _1cte00',
        (7, 5)),
    # small_box
    'CStg10BoxS06Func': ('_1ahe01 _1ahe00 _1ahe00 _1ahe00', (2, 1)),
    'CStg10BoxS07Func': ('_1ame01 _1ame00 _1ame00 _1ame00', (2, 1)),
    'CStg10BoxS08Func': ('_1ate01 _1ate00 _1ate00 _1ate00', (2, 1)),
    # rock_05
    'CStg05Rock06Func': (
        '_2rocktop00 _2rocktop01 _2rocktop02 _2rocktop00 _2rocktop01 '
        '_2rocktop02 _2rocktop00 _2rocktop01',
        (3, 0)),
    'CStg05Rock07Func': (
        '_2rockn00 _2rockn01 _2rockn02 _2rockn00 _2rockn01 _2rockn02 '
        '_2rockn00 _2rockn01',
        (3, 1)),
    'CStg05Rock08Func': (
        '_2rocktop00 _2rocktop01 _2rocktop02 _2rocktop00 _2rocktop01 '
        '_2rocktop02 _2rocktop00 _2rocktop01',
        (3, 1)),
    # itif_1
    'CStgItif01Func': (
        '_1it00 _1it01 _1it02 _1it03 _1itha01 _1itha02 _1itha03 _1itha04',
        (0,)),
    # itif_2
    'CStgItif02Func': (
        '_1it00 _1it01 _1it02 _1it03 _1itha01 _1itha02 _1itha03 _1itha04',
        (2,)),
    # board
    'CStg02Kanban1Func': (
        '_5kanban00 _5kanban01 _5kanban02 _5kanban03 _5kanban10 _5kanban03 '
        '_5kanban10 _5kanban03',
        (5, 3)),
    'CStg02Kanban2Func': (
        '_5kanban04 _5kanban05 _5kanban06 _5kanban07 _5kanban08 _5kanban09 '
        '_5kanban08 _5kanban09',
        (6, 4)),
    'CStg02SakuFunc': (
        '_5saku _5saku1 _5saku2 _5saku3 _5saku4 _5saku4 _5saku4 _5saku4',
        (5, 4)),
    # barrel
    'CStg12Barrel01Func': (
        '_8taruk06 _8taruk07 _8taruk08 _8taruk09 _8taruk10 _8taruk11 '
        '_8taruk12 _8taruk12',
        (7, 6)),
    'CStg12Barrel02Func': (
        '_8taruk00 _8taruk01 _8taruk02 _8taruk03 _8taruk04 _8taruk05 '
        '_8taruk05 _8taruk05',
        (6, 5)),
    'CStg12JarFunc': (
        '_1tubok03 _1tubok04 _1tubok05 _1banana _1tubok03 _1tubok04 '
        '_1tubok05 _1tubok03',
        (4, 4)),
    'CStg12BenchFunc': (
        '_8benk00 _8benk01 _8benk02 _8benk03 _8benk03 _8benk03 _8benk03 '
        '_8benk03',
        (4, 4)),
    'CStg12WellFunc': (
        '_1ido00B2 _1ido00B3 _1ido00B4 _1ido00B5 _1ido00B6 _1ido00B7 '
        '_1ido00B8 _1ido00B8',
        (7, 6)),
    'CStg12ChairFunc': (
        '_1bedk00 _1bedk01 _1bedk02 _1bedk03 _1bedk04 _1bedk04 _1bedk04 '
        '_1bedk04',
        (5, 4)),
    # highway
    'CStg02HIWay17Func': (
        '_1bhw03 _1bhw04 _1bhw05 _1hwef00 _1hwef01 _1hwef00 _1hwef01 '
        '_1hwef00',
        (5, 3)),
    'CStg02HIWay18Func': (
        '_1bhw06 _1bhw07 _1bhw08 _1bhw09 _1hwef2 _1hwef3 _1hwef2 _1hwef3',
        (6, 4)),
    'CStg02HIWay19Func': (
        '_1bhw10 _1bhw11 _1bhw12 _1bhw13 _1bhw14 _1hwef4 _1hwef5 _1hwef4',
        (7, 5)),
    'CStg02HIWay20Func': (
        '_1bhw15 _1bhw16 _1bhw17 _1bhw18 _1hwef6 _1hwef7 _1hwef6 _1hwef7',
        (6, 4)),
    'CStg02HIWay21Func': (
        '_1bhw19 _1bhw20 _1bhw21 _1bhw22 _1hwef8 _1hwef9 _1hwef8 _1hwef9',
        (6, 4)),
    'CStg02HIWay22Func': (
        '_1bhw23 _1bhw24 _1bhw25 _1bhw26 _1hwef10 _1hwef11 _1hwef10 '
        '_1hwef11',
        (6, 4)),
    # house_05
    'CStg05House01Func': (
        '_1house00 _1house02 _1house27 _1house01 _1house03 _1house28 _1hk00'
        ' _1hkm00',
        (8, 6)),
    'CStg05House02Func': (
        '_1house07 _1house29 _1house04 _1house30 _1house06 _1house05 '
        '_1hkm02 _1hk01',
        (8, 6)),
    'CStg05House03Func': (
        '_1house09 _1house10 _1house12 _1house08 _1house31 _1house11 _1hk02'
        ' _1hkm03',
        (8, 6)),
    'CStg05House04Func': (
        '_1house14 _1house16 _1house15 _1house17 _1house33 _1house32 _1hk03'
        ' _1hkm04',
        (8, 6)),
    'CStg05House05Func': (
        '_1house37 _1house36 _1house34 _1house19 _1house18 _1house35 '
        '_1hkm05 _1hk04',
        (8, 6)),
    'CStg05House06Func': (
        '_1house24 _1house26 _1house38 _1house23 _1house25 _1house39 _1hk05'
        ' _1hkm06',
        (8, 6)),
    # house_12
    'CStg12House01Func': (
        '_1house2 _1house4 _1house5 _1house6 _1house7 _1house8 _1house9 '
        '_1house10',
        (8, 8)),
    'CStg12House02Func': (
        '_1house01 _1house02 _1house03 _1house04 _1house05 _1house07 '
        '_1house06 _1house08',
        (8, 8)),
    # large_rock_05
    'CStg05Lrock01Func': (
        '_2rock402 _2rock401 _2rock403 _2rock404 _2rock400 _2rockm00 '
        '_2rockm00 _2rockm00',
        (6,)),
    'CStg05Lrock02Func': (
        '_2rock103 _2rock100 _2rock102 _2rock101 _2rockm01 _2rockm01 '
        '_2rockm01 _2rockm01',
        (5,)),
    'CStg05Lrock03Func': (
        '_2rock01 _2rock02 _2rock03 _2rock00 _2rockm03 _2rockm03 _2rockm03 '
        '_2rockm03',
        (5,)),
    'CStg05Lrock04Func': (
        '_2rock301 _2rock302 _2rock300 _2rockm04 _2rockm04 _2rockm04 '
        '_2rockm04 _2rockm04',
        (4,)),
    'CStg05Lrock05Func': (
        '_2rock202 _2rock201 _2rock200 _2rockm05 _2rockm05 _2rockm05 '
        '_2rockm05 _2rockm05',
        (4,)),
    # bush
    'CStgBush01Func': (
        '_8tref09 _8tref39 _8tref11 _8AFtref12 _8tref13 _8tref11 _8AFtref12'
        ' _8tref13',
        (5,)),
    'CStgBush02Func': (
        '_8tref19 _8tref20 _8tref21 _8AFtref22 _8tref23 _8tref21 _8AFtref22'
        ' _8tref23',
        (5,)),
    # agessa_bush
    'CStg02BushAgessaFunc': (
        '_8AFajia03 _8AFajib03 _8ajic03 _8ajid03 _8AFajia03 _8AFajib03 '
        '_8AFajia03 _8AFajib03 _8AFajia03 _8AFajib03 _8ajic03 _8ajid03 '
        '_8AFajia03 _8AFajib03 _8AFajia03 _8AFajib03',
        (4,)),
    # bush_02
    'CStg02BushGTreeFunc': (
        '_8AFgtree _8AFgtree1 _8AFgtree _8AFgtree1 _8AFgtree _8AFgtree1 '
        '_8AFgtree _8AFgtree1',
        (2,)),
    # bush_06
    'CStg06T00BushFunc': (
        '_8haef18 _8haef19 _8haef20 _8haef21 _8haef22 _8haef23 _8AFhaef14 '
        '_8AFhaef15',
        (8,)),
    # tree
    'CStgTree01Func': (
        '_8tree00ef _8AFtref03 _8tref04 _8tref10 _8tref26 _8tref00 _8tref01',
        ()),
    'CStgTree02Func': (
        '_8tree01ef _8tref31 _8AFtref32 _8tref33 _8tref34 _8tref6 _8tref7',
        ()),
    'CStgTree03Func': (
        '_8tree03ef _8tref35 _8AFtref36 _8tref37 _8tref38 _8tref8 _8tref9',
        ()),
    'CStgTree04Func': (
        '_8tree04ef _8tref27 _8AFtref28 _8tref29 _8tref30 _8tref4 _8tref5',
        ()),
    # tree_02
    'CStg02TreeLFunc': (
        '_8ltree _8AFgtree6 _8AFgtree7 _8AFgtree6 _8AFgtree7 _8AFgtree6 '
        '_8AFgtree7 _8AFgtree6',
        (3,)),
    'CStg02TreeRkFunc': (
        '_8rktree _8AFgtree2 _8AFgtree3 _8AFgtree2 _8AFgtree3 _8AFgtree2 '
        '_8AFgtree3 _8AFgtree2',
        (3,)),
    'CStg02TreeRnFunc': (
        '_8rntree _8AFgtree4 _8AFgtree5 _8AFgtree4 _8AFgtree5 _8AFgtree4 '
        '_8AFgtree5 _8AFgtree4',
        (3,)),
    # tree_03
    'CStg03TreeHagikiFunc': (
        '_8maki _1AFleaf2 _1AFleaf5 _1AFleaf8 _1AFleaf11 _1AFkasu _1AFkasu1'
        ' _1AFkasu2',
        (0, 1)),
    'CStg03TreeHajikiFunc': (
        '_8magek _1AFleaf13 _1AFleaf15 _1AFleaf20 _1AFleaf23 _1AFkasu6 '
        '_1AFkasu7 _1AFkasu8',
        (0, 1)),
    'CStg03TreeSmkiiFunc': (
        '_8smone _1AFleaf25 _1AFleaf28 _1AFleaf31 _1AFleaf34 _1AFkasu9 '
        '_1AFkasu10 _1AFkasu11',
        (0, 1)),
    'CStg03TreeWoodeFunc': (
        '_8smeg _1AFleaf38 _1AFleaf40 _1AFleaf42 _1AFleaf47 _1AFkasu13 '
        '_1AFkasu14 _1AFkasu16',
        (0, 1)),
    'CStg03TreeTaibbFunc': (
        '_8skark _1AFhappa _1AFhappa3 _1AFhappa9 _1AFhappa10 _1AFhkasu '
        '_1AFhkasu2 _1AFhkasu3',
        (0, 4)),
    'CStg03TreeTaiooFunc': (
        '_8skars _1AFhappa13 _1AFhappa14 _1AFhappa15 _1AFhappa20 '
        '_1AFhappa23 _1AFhkasu4 _1AFhkasu7',
        (1, 4)),
    'CStg03TreeOkbggFunc': (
        '_8okki _1AFhappa25 _1AFhappa29 _1AFhappa34 _1AFhappa35 _1AFhkasu9 '
        '_1AFhkasu10 _1AFhkasu11',
        (0, 4)),
    'CStg03TreeOkillFunc': (
        '_8okbb _1AFhappa52 _1AFhappa53 _1AFhappa55 _1AFhappa57 _1AFhappa59'
        ' _1AFhkasu16 _1AFhkasu17',
        (1, 4)),
    'CStg03TreeOkokkFunc': (
        '_8kiio _1AFhappa37 _1AFhappa38 _1AFhappa40 _1AFhappa43 _1AFhappa47'
        ' _1AFhkasu13 _1AFhkasu15',
        (1, 4)),
    # tree_06
    'CStg06YashiTreeFunc': (
        '_8yasief21 _8AFyha00 _8AFyha01 _8AFyha02 _8AFyha03 _8haef13 '
        '_8haef14 _8haef14',
        (7, 2)),
    'CStg06T01TreeFunc': (
        '_8tree01ef _8haef00 _8haef03 _8AFhaef04 _8AFhaef06 _8haef01 '
        '_8haef05 _8haef02',
        (8, 0)),
    'CStg06T06TreeFunc': (
        '_8tree00ef _8haef17 _8haef16 _8haef15 _8AFhaef10 _8AFhaef13 '
        '_8haef12 _8haef08',
        (8, 0)),
    # tree_12
    'CStg12Tree01Func': (
        '_8ltreek00 _8AFtreek01 _8AFtreek02 _8AFtreek01 _8AFtreek02 '
        '_8AFtreek01 _8AFtreek02',
        ()),
    # agessa
    'CStg05AgessaSFunc': (
        '_8ajissas _8AFajia01 _8AFajib01 _8ajic01 _8ajid01 _8AFajia01 '
        '_8AFajib01',
        (5,)),
    'CStg05AgessaMFunc': (
        '_8ajissam _8AFajia00 _8AFajib00 _8ajic00 _8ajid00 _8AFajia00 '
        '_8AFajib00',
        (5,)),
    'CStg05AgessaLFunc': (
        '_8ajissat _8AFajia02 _8AFajib02 _8ajic02 _8ajid02 _8AFajia02 '
        '_8AFajib02',
        (5,)),
    # large_rock_01
    'CStg01Lrock01Func': (
        '_2itief00 _2itief01 _2itief02 _2itief03 _2itief04 _2itief05 '
        '_2itief06 _2itief07',
        (8, 8, 4)),
    'CStg01Lrock02Func': (
        '_2itief08 _2itief09 _2itief10 _2itief63 _2itief12 _2itief11 '
        '_2itief13 _2itief14',
        (8, 8, 3)),
    'CStg01Lrock03Func': (
        '_2itief16 _2itief15 _2itief17 _2itief19 _2itief18 _2itief21 '
        '_2itief20 _2itief22',
        (8, 8, 3)),
    'CStg01Lrock04Func': (
        '_2itief23 _2itief25 _2itief24 _2itief27 _2itief26 _2itief28 '
        '_2itief29 _2itief30',
        (8, 8, 3)),
    'CStg01Lrock05Func': (
        '_2itief31 _2itief32 _2itief33 _2itief35 _2itief36 _2itief34 '
        '_2itief37 _2itief38',
        (8, 8, 3)),
    'CStg01Lrock06Func': (
        '_2itief40 _2itief39 _2itief41 _2itief45 _2itief42 _2itief43 '
        '_2itief44 _2itief46',
        (8, 8, 3)),
    'CStg01Lrock07Func': (
        '_2itief48 _2itief49 _2itief50 _2itief47 _2itief51 _2itief53 '
        '_2itief52 _2itief54',
        (8, 8, 4)),
    'CStg01Lrock08Func': (
        '_2itief55 _2itief56 _2itief57 _2itief58 _2itief59 _2itief61 '
        '_2itief60 _2itief62',
        (8, 8, 4)),
    # car
    'CStg02Wagon1Func': (
        '_1wg1 _1wg00 _1wg2 _1wgk00 _1wg10 _1wg12 _1wg13 _1wg14',
        (8, 8)),
    'CStg02Wagon2Func': (
        '_1wg10 _1wg12 _1wg13 _1wg14 _1wg1 _1wg00 _1wg2 _1wgk00',
        (8, 5)),
    'CStg02Fiat1Func': (
        '_1fiatto06 _1fiatto7 _1fiatto9 _1fiatto10 _1fiatto11 _1fiatto12 '
        '_1fiattok2 _1fiattok3',
        (8, 6)),
    'CStg02Fiat2Func': (
        '_1fiatto06 _1fiatto11 _1fiatto12 _1fiatto13 _1fiattok2 _1fiattok3 '
        '_1fiattok2 _1fiattok3',
        (6, 6)),
    'CStg02Fiat3Func': (
        '_1fiatto19 _1fiatto15 _1fiatto16 _1fiatto17 _1fiatto18 _1fiatto20 '
        '_1fiattok5 _1fiattok4',
        (8, 6)),
    'CStg02Fiat4Func': (
        '_1fiatto19 _1fiatto20 _1fiatto21 _1fiatto22 _1fiattok6 _1fiattok7 '
        '_1fiattok6 _1fiattok7',
        (6, 6)),
    'CStg02SkyCar1Func': (
        '_1sk08 _1sk00 _1sk01 _1sk02 _1sk03 _1sk05 _1skk04 _1skk06',
        (8, 8)),
    'CStg02SkyCar2Func': (
        '_1AFsk00 _1sk10 _1sk11 _1sk12 _1skk9 _1skk10 _1skk9 _1skk10',
        (6, 6)),
    'CStg02SkyCar3Func': (
        '_1AFsky04 _1sky06 _1sky07 _1sky08 _1sky09 _1skk7 _1skk8 _1skk7',
        (7, 7)),
    'CStg02TaxiFunc': (
        '_1taxi07 _1taxi04 _1taxi08 _1taxi03 _1taxi05 _1taxi06 _1taxi05 '
        '_1taxi06',
        (6, 6)),
    # dust_box
    'CStg02DustBoxFunc': (
        '_4dustbox _4dustbox2 _4dustbox3 _4dustbox4 _4dustbox5 _4dustbox3 '
        '_4dustbox4 _4dustbox5',
        (5, 5)),
    # telephone_box
    'CStg02TelBoxFunc': (
        '_1telbox _1telbox3 _1telbox2 _1telbox4 _1telbox5 _1telboxh '
        '_1telboxh1 _1telboxh',
        (7, 5)),
    # sky_car_03
    'CStg03SkycaFunc': (
        '_1AFskycarr _1skycarr _1skycarr1 _1skycarr2 _1skycarr3 '
        '_1AFskycarr1 _1skycarr4 _1skycarr5',
        (8, 7)),
    # tent
    'CStg03TentuFunc': (
        '_1AFtento _1tentt _1tentt1 _1tentt2 _1tentt3 _1tentt4 _1tentt5 '
        '_1tentt6',
        (8, 1)),
    # yellow_car
    'CStg03YerowFunc': (
        '_1AFyerwe _1yerwe5 _1yerwe _1yerwe2 _1yerwe4 _1yerwe1 _1yerwe3 '
        '_1yerwe6',
        (8, 5)),
    # tank_07
    'CStg07Tank1Func': (
        '_1scim _1scim1 _1scim2 _1scim3 _1scim4 _1part6 _1part7 _1part6',
        (7, 7)),
    'CStg07Tank2Func': (
        '_1scim7 _1scim5 _1scim6 _1part91 _1part92 _1part93 _1part94 '
        '_1part93',
        (7, 7)),
    'CStg07Tank3Func': (
        '_1scims38 _1scims04 _1scims34 _1scims35 _1scims36 _1scims37 '
        '_1part95 _1part96',
        (8, 8)),
    'CStg07Tank4Func': (
        '_1scims01A8 _1scims01A3 _1scims01A4 _1scims01A5 _1scims01A7 '
        '_1scims01A9 _1part103 _1part104',
        (8, 8)),
    # coconut
    'CStg06YashinoMIFunc': (
        '_8yasitaef _8yasitaef1 _8AFyha04 _8AFyha05 _8AFyha06 _8AFyha04 '
        '_8AFyha05 _8AFyha06',
        (5, 2)),
    # tower_03
    'CStg03TowerStouurFunc': (
        '_1towerr1 _1towerr2 _1towerr3 _1towerr4 _1towerr5 _1towerr6 '
        '_1towerr7',
        ()),
    'CStg03TowerStoulFunc': (
        '_1towerl1 _1towerl2 _1towerl3 _1towerl4 _1towerl5 _1towerl6 '
        '_1towerl7',
        ()),
    # tower_07
    'CStg07TowerCellFunc': (
        '_1hasira6 _1hasira5 _1hasira4 _1hasira8 _1hasira9 _1hasira3 '
        '_1hasira2',
        ()),
    # palm_03
    'CStg03YashiYashlFunc': (
        '_1AFyashil _1AFkasu17 _1AFkasu19 _1AFkasu20 _1AFkasu21',
        ()),
    'CStg03YashiYasirFunc': (
        '_1AFyashir1 _1AFkasu22 _1AFkasu23 _1AFkasu24 _1AFkasu25',
        ()),
    # tower_04
    'CStg04ToubuFunc': (
        '_1toubu3 _1toubu4 _1toubu5 _1toubu6 _1toubu7 _1kakel6 _1kakel5 '
        '_1kakel1',
        ()),
    # tower_04_top
    'CStg04Toubu1Func': (
        '_1toubu _1toubu1 _1toubu2 _1kakel4 _1kakel7 _1kakel _1kakel2 '
        '_1kakel3',
        ()),
    # parasol
    'CStg06ParasolFunc': ('_2kasaef00 _2kasaef01', ()),
    # tank_07_h
    'CStg07TankHFunc': (
        '_1scims10B1 _1scims10B2 _1scims10B3 _1scims10B4 _1part70 _1part71',
        ()),
    # tank_07_f
    'CStg07TankFFunc': (
        '_1scims46 _1scims44 _1scims45 _1scims47 _1scims48 _1scims49 '
        '_1scims50',
        ()),
    # airplane
    'CStg07AirplaneFunc': (
        '_1scims111 _1scims21 _1scims105 _1scims106 _1scims107 _1scims108 '
        '_1scims109 _1part113',
        ()),
    # car_12
    'CStg12CarFunc': (
        '_1cark00 _1sgmk42 _1cark06 _1cark07 _1cark01 _1cark05 _1cark04 '
        '_1cark03',
        ()),
    # lizard
    'CStg01LizardFunc': ('_1sgmk02A _1sgmk02B _1sgmk02C', ()),
    # mouse
    'CStg02MouseFunc': ('_4sgmk07A _4sgmk07B', ()),
    # street_light
    'CStg02St147Func': ('', ()),
    'CStg02GaitouFunc': ('', ()),
    'CStg02StreetFunc': ('', ()),
    'CStg02OnewayFunc': ('', ()),
    'CStg02OneLightFunc': ('', ()),
    'CStg02LightFunc': ('', ()),
    'CStg02TwoLightFunc': ('', ()),
    # post
    'CStg02PostFunc': ('', ()),
    # fire_hydrant
    'CStg02FireplugFunc': ('_8AFUVsgmk09', ()),
    # spaceship
    'CStg02SpaceshipFunc': ('', ()),
    # bu_06
    'CStg06BuFunc': ('', ()),
    # rocket
    'CStg07RocketFunc': ('', ()),
}

# These find pieces by position: this many of the group's first children, in
# file order, before any names above.
ORDERED_PIECES = {
    'street_light': 7, 'post': 1, 'spaceship': 1, 'bu_06': 1, 'fire_hydrant': 1}

# Slots from this one on are copies of the first piece with the same name.
# An integer picks one of the class's values; None means there are no copies.
FIRST_COPY = {
    'large_box': 0, 'small_box': 0, 'rock_05': 0, 'itif_1': None,
    'itif_2': None, 'board': 0, 'barrel': 0, 'highway': 0, 'house_05': 0,
    'house_12': 0, 'large_rock_05': 0, 'bush': 0, 'agessa_bush': 0,
    'bush_02': 0, 'bush_06': 0, 'tree': None, 'tree_02': 0, 'tree_03': None,
    'tree_06': 0, 'tree_12': None, 'agessa': 0,
    'large_rock_01': 0, 'car': 0, 'dust_box': 0, 'telephone_box': 0,
    'sky_car_03': 0, 'tent': 0, 'yellow_car': 0, 'tank_07': 0, 'coconut': 0,
}
TREE_12_FIRST_COPY = 3  # a constant in the code, 0x2A7E20

# family: (speed table, one row per variant, spin table, one row per variant)
NUMBERS = {
    'large_box': (
        0x48E530, (
            (0.9, 0.9, 0.9, 0.9, 1.7, 1.7, 1.7, 1.7),
            (0.1, 0.17, 0.16, 0.15, 0.2, 0.15, 0.8, 0.75),
        ), 0x48E570, (
            (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5),
            (0.2, 0.2, 0.4, 0.4, 0.1, 0.3, 0.2, 0.2),
        )),
    'small_box': (
        0x48E690, (
            (0.9, 0.9, 1.7, 1.7),
            (0.1, 0.17, 0.5, 0.85),
        ), 0x48E6B0, (
            (0.2, 0.2, 0.4, 0.3),
            (0.2, 0.2, 0.6, 0.4),
        )),
    'rock_05': (
        0x4891F0, (
            (0.9, 0.9, 0.9, 0.9, 1.7, 1.7, 1.7, 1.7),
            (0.1, 0.17, 0.16, 0.15, 0.5, 0.85, 0.8, 0.75),
        ), 0x489230, (
            (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5),
            (0.2, 0.2, 0.4, 0.4, 0.6, 0.4, 0.2, 0.2),
        )),
    'itif': (
        0x48B1E0, (
            (0.9, 0.9, 0.9, 0.9, 1.7, 1.7, 1.7, 1.7),
            (0.1, 0.17, 0.16, 0.15, 0.5, 0.85, 0.8, 0.75),
        ), 0x48B220, (
            (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5),
            (0.2, 0.2, 0.4, 0.4, 0.6, 0.4, 0.2, 0.2),
        )),
    'board': (
        0x486150, (
            (1.5, 1.4, 1.3, 1.6, 2.5, 2.4, 2.3, 2.6),
            (0.1, 0.17, 0.16, 0.15, 0.5, 0.85, 0.8, 0.75),
        ), 0x486190, (
            (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5),
            (0.2, 0.2, 0.4, 0.4, 0.6, 0.4, 0.2, 0.2),
        )),
    'barrel': (
        0x48E930, (
            (1.5, 1.4, 1.3, 1.6, 2.5, 2.4, 2.3, 2.6),
            (0.1, 0.17, 0.16, 0.15, 0.5, 0.85, 0.8, 0.75),
        ), 0x48E970, (
            (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5),
            (0.2, 0.2, 0.4, 0.4, 0.6, 0.4, 0.2, 0.2),
        )),
    'highway': (
        0x486510, (
            (1.5, 2.0, 2.5, 3.0, 3.5, 3.0, 2.5, 2.0),
            (0.1, 0.17, 0.16, 0.15, 0.5, 0.85, 0.8, 0.75),
        ), 0x486550, (
            (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5),
            (0.2, 0.2, 0.4, 0.4, 0.3, 0.4, 0.2, 0.2),
        )),
    'house_05': (
        0x488FD0, (
            (1.5, 2.0, 2.5, 3.0, 3.5, 3.0, 2.5, 2.0),
            (0.3, 0.7, 0.6, 0.5, 0.5, 0.85, 0.4, 0.75),
        ), 0x489010, (
            (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5),
            (0.2, 0.2, 0.4, 0.4, 0.3, 0.4, 0.2, 0.2),
        )),
    'house_12': (
        0x48EB60, (
            (1.5, 2.0, 2.5, 3.0, 3.5, 3.0, 2.5, 2.0),
            (0.3, 0.7, 0.6, 0.5, 0.5, 0.85, 0.4, 0.75),
        ), 0x48EBA0, (
            (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5),
            (0.2, 0.2, 0.4, 0.4, 0.3, 0.4, 0.2, 0.2),
        )),
    'large_rock_05': (
        0x489100, (
            (0.9, 0.9, 0.9, 0.9, 1.7, 1.7, 1.7, 1.7),
            (0.1, 0.17, 0.16, 0.15, 0.5, 0.85, 0.8, 0.75),
        ), 0x489140, (
            (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5),
            (0.2, 0.2, 0.4, 0.4, 0.6, 0.4, 0.2, 0.2),
        )),
    'bush': (
        0x48B090, (
            (0.3, 0.6, 0.4, 0.55, 0.3, 0.6, 0.4, 0.55),
            (1.3, 1.6, 1.4, 1.55, 1.3, 1.6, 1.4, 1.55),
        ), 0x48B0D0, (
            (0.3, 0.5, 0.6, 0.55, 0.4, 0.3, 0.5, 0.6),
        )),
    'agessa_bush': (
        0x4883E0, (
            (0.3, 0.6, 0.4, 0.55, 0.3, 0.6, 0.4, 0.55, 0.3, 0.6, 0.4, 0.55,
            0.3, 0.6, 0.4, 0.55),
            (1.3, 1.6, 1.4, 1.55, 1.3, 1.6, 1.4, 1.55, 1.3, 1.6, 1.4, 1.55,
            1.3, 1.6, 1.4, 1.55),
        ), 0x488460, (
            (0.3, 0.5, 0.6, 0.55, 0.4, 0.3, 0.5, 0.6, 0.3, 0.5, 0.6, 0.55,
            0.4, 0.3, 0.5, 0.6),
        )),
    'bush_02': (
        0x4861F0, (
            (0.3, 0.6, 0.4, 0.55, 0.3, 0.6, 0.4, 0.55),
            (1.3, 1.6, 1.4, 1.55, 1.3, 1.6, 1.4, 1.55),
        ), 0x486230, (
            (0.3, 0.5, 0.6, 0.55, 0.4, 0.3, 0.5, 0.6),
        )),
    'bush_06': (
        0x487A60, (
            (0.3, 0.6, 0.4, 0.5, 0.3, 0.6, 0.4, 0.55),
            (0.3, 0.5, 0.7, 0.8, 0.3, 0.6, 0.4, 0.55),
        ), 0x487AA0, (
            (0.3, 0.5, 0.6, 0.55, 0.4, 0.3, 0.5, 0.6),
        )),
    'tree': (
        0x48B3C0, (
            (3.0, 0.2, 0.2, 0.3, 0.5, 0.5, 0.4),
            (3.0, 0.6, 0.6, 0.5, 0.45, 1.2, 1.2),
        ), 0x48B400, (
            (0.025, 0.3, 0.5, 0.4, 0.55, 0.6, 0.3),
        )),
    'tree_12': (
        0x48EAB0, (
            (3.0, 0.2, 0.2, 0.3, 0.5, 0.5, 0.4),
            (3.0, 0.6, 0.6, 0.5, 0.45, 1.2, 1.2),
        ), 0x48EAF0, (
            (0.025, 0.3, 0.5, 0.4, 0.55, 0.6, 0.3),
        )),
    'agessa': (
        0x4882E0, (
            (3.0, 0.2, 0.2, 0.3, 0.5, 0.5, 0.4),
            (3.0, 0.6, 0.6, 0.5, 0.45, 1.2, 1.2),
        ), 0x488320, (
            (0.025, 0.3, 0.5, 0.4, 0.55, 0.6, 0.3),
        )),
    'tree_02': (
        0x4867E0, (
            (3.0, 0.2, 0.2, 0.3, 0.5, 0.5, 0.4, 0.4),
            (3.0, 1.2, 1.2, 1.0, 0.9, 2.4, 2.4, 2.4),
        ), 0x486820, (
            (0.025, 0.3, 0.5, 0.4, 0.55, 0.6, 0.3, 0.45),
        )),
    'tree_06': (
        0x487E80, (
            (3.0, 0.4, 0.4, 0.6, 1.0, 1.0, 0.8, 0.8),
            (3.0, 0.6, 0.6, 0.5, 0.45, 1.2, 1.2, 1.2),
        ), 0x487EC0, (
            (0.025, 0.3, 0.5, 0.4, 0.55, 0.6, 0.3, 0.45),
        )),
    'tree_03': (
        0x48A7E0, (
            (3.0, 0.2, 0.2, 0.3, 0.5, 0.5, 0.4, 0.4),
            (3.0, 0.6, 0.6, 0.5, 0.45, 1.2, 1.2, 1.2),
            (3.0, 0.2, 0.2, 0.3, 0.5, 0.5, 0.4, 0.4),
            (3.0, 0.6, 0.6, 0.5, 0.45, 0.45, 1.2, 1.2),
        ), 0x48A860, (
            (0.025, 0.3, 0.5, 0.4, 0.55, 0.6, 0.3, 0.45),
        )),
}

# family: (table of sideways gusts, values)
GUSTS = {
    'bush': (0x48B080, (0.05, 0.025, -0.025, -0.05)),
    'agessa_bush': (0x4883D0, (0.05, 0.025, -0.025, -0.05)),
    'bush_02': (0x4861E0, (0.05, 0.025, -0.025, -0.05)),
    'bush_06': (0x487A50, (0.05, 0.025, -0.025, -0.05)),
    'tree': (0x48B3B0, (0.1, -0.1, 0.075, -0.075)),
    'tree_02': (0x4867D0, (0.1, -0.1, 0.075, -0.075)),
    'tree_03': (0x48A7D0, (0.1, -0.1, 0.075, -0.075)),
    'tree_06': (0x487E70, (0.1, -0.1, 0.075, -0.075)),
    'tree_12': (0x48EAA0, (0.1, -0.1, 0.075, -0.075)),
    'agessa': (0x4882D0, (0.1, -0.1, 0.075, -0.075)),
}

# family: {kind of number: ((table address, one row of values), ...)}
OBJECT_NUMBERS = {
    'large_rock_01': {
        'speed': (
            (0x48B2E0, (0.1, 0.37, 0.46, 0.15, 0.5, 0.85, 0.8, 0.75)),
        ),
        'spin': (
            (0x48B300, (0.015, 0.023, 0.03, 0.01, 0.035, 0.019, 0.027, 0.02)),
        ),
    },
    'car': {
        'speed': (
            (0x486280, (0.89, 0.95, 0.91, 1.01, 0.96, 0.9, 0.97, 1.02)),
        ),
        'gravity': (
            (0x4862A0, (-0.1, -0.08, -0.095, -0.056, -0.063, -0.06, -0.088,
                       -0.079)),
        ),
        'spin': (
            (0x4862C0, (0.2, 0.7, 0.38, 0.35, 0.7, 0.1, 0.7, 0.7)),
        ),
    },
    'dust_box': {
        'speed': (
            (0x4862E0, (1.5, 1.4, 1.3, 1.6, 2.5, 2.4, 2.3, 2.6)),
            (0x486300, (0.1, 0.17, 0.16, 0.15, 0.5, 0.85, 0.8, 0.75)),
        ),
        'spin': (
            (0x486320, (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5)),
            (0x486340, (0.2, 0.2, 0.4, 0.4, 0.6, 0.4, 0.2, 0.2)),
        ),
    },
    'telephone_box': {
        'speed': (
            (0x486710, (1.5, 1.4, 1.3, 1.6, 2.5, 2.4, 2.3, 2.6)),
            (0x486730, (0.1, 0.17, 0.16, 0.15, 0.5, 0.85, 0.8, 0.75)),
        ),
        'spin': (
            (0x486750, (0.2, 0.1, 0.2, 0.2, 0.2, 0.15, 0.55, 0.75)),
            (0x486770, (0.1, 0.1, 0.2, 0.2, 0.3, 0.2, 0.1, 0.1)),
        ),
    },
    'sky_car_03': {
        'speed': (
            (0x48A5A0, (0.89, 0.95, 0.91, 1.01, 0.96, 0.9, 0.97, 1.02)),
        ),
        'gravity': (
            (0x48A5C0, (-0.1, -0.08, -0.095, -0.056, -0.063, -0.06, -0.088,
                       -0.079)),
        ),
        'spin': (
            (0x48A5E0, (0.2, 0.7, 0.38, 0.35, 0.7, 0.1, 0.7, 0.7)),
        ),
    },
    'tent': {
        'speed': (
            (0x48A630, (0.875, 1.7, 1.0, 1.5, 3.0, 4.2, 2.8, 3.5)),
        ),
        'spin': (
            (0x48A670, (0.1, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5)),
        ),
    },
    'yellow_car': {
        'speed': (
            (0x48AA90, (1.3, 1.7, 1.0, 1.5, 3.0, 4.2, 2.8, 3.5)),
        ),
        'spin': (
            (0x48AAD0, (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5)),
        ),
        'angle': (
            (0x48AB10, (-0.41887903, 0.5235988, 0.0, 0.5235988, -0.5235988,
                       0.0, 0.61086524, 1.5707964)),
        ),
    },
    'tank_07': {
        'speed': (
            (0x487680, (0.9, 0.89, 0.95, 0.91, 1.01, 0.96, 0.97, 1.02)),
        ),
        'gravity': (
            (0x4876A0, (-0.06, -0.1, -0.08, -0.095, -0.056, -0.063, -0.088,
                       -0.079)),
        ),
        'spin': (
            (0x4876C0, (0.1, 0.2, 0.3, 0.38, 0.35, 0.3, 0.3, 0.2)),
        ),
    },
    'coconut': {
        'speed': (
            (0x488050, (0.1, 0.17, 0.16, 0.15, 0.5, 0.85, 0.8, 0.75)),
        ),
        'spin': (
            (0x488070, (0.2, 0.2, 0.4, 0.4, 0.6, 0.4, 0.2, 0.2)),
        ),
    },
    'tower_03': {
        'speed': (
            (0x48A6B0, (0.0, 0.0, 0.5, 0.3, 0.3, 0.5, 0.5)),
        ),
        'gravity': (
            (0x48A6D0, (-0.12, -0.12, -0.18, -0.17, -0.18, -0.2, -0.185)),
        ),
        'spin': (
            (0x48A6F0, (0.02, 0.02, 0.02, 0.02, 0.02, 0.02, 0.02)),
        ),
    },
    'tower_07': {
        'speed': (
            (0x487820, (1.4, 1.4, 1.0, 0.6, 0.6, 1.0, 1.0)),
        ),
        'gravity': (
            (0x487840, (-0.12, -0.12, -0.18, -0.17, -0.18, -0.2, -0.185)),
        ),
        'spin': (
            (0x487860, (0.02, 0.02, 0.02, 0.02, 0.02, 0.02, 0.02)),
        ),
    },
    'palm_03': {
        'speed': (
            (0x48A9C0, (3.0, 2.5, 1.5, 2.4, 1.4)),
        ),
        'spin': (
            (0x48A9E0, (0.025, 0.55, 0.6, 0.3, 0.45)),
        ),
        'crown': (
            (0x4F8A44, (1.0, -0.1, -0.03)),
        ),
        'topple': (
            (0x4F8A28, (45.0, 15.0, -0.13, -0.06, -0.3, -0.0003)),
        ),
    },
    'tower_04': {
        'speed': (
            (0x486F30, (1.4, 1.3, 1.2, 1.26, 0.25, 2.4, 2.3, 2.2)),
            (0x486F90, (0.5, 0.47, 0.22, 0.2, 0.0, 1.2, 1.4, 1.3)),
            (0x486FB0, (0.1, 0.09, 0.04, 0.035, 0.0, 1.2, 1.4, 1.3)),
        ),
        'gravity': (
            (0x486F50, (-0.14, -0.15, -0.125, -0.12, -0.1, -0.2, -0.15,
                       -0.18)),
            (0x486FD0, (-0.0005, -0.00055, -0.00045, -0.00047, -0.0003, -0.2,
                       -0.15, -0.18)),
            (0x486FF0, (-0.0005, -0.00055, -0.00045, -0.00047, -0.0003, -0.2,
                       -0.15, -0.18)),
        ),
        'spin': (
            (0x486F70, (0.04, 0.02, 0.03, 0.025, 0.01, 0.6, 0.45, 0.5)),
            (0x487010, (0.013, 0.014, 0.01, 0.009, 0.005, 0.6, 0.45, 0.5)),
            (0x487030, (0.008, 0.009, 0.005, 0.004, 0.002, 0.6, 0.45, 0.5)),
        ),
        'height': (
            (0x486EA0, (53.0, 52.0, 55.0, 56.0, 80.0)),
            (0x486EB4, (18.0, 17.0, 20.0, 21.0, 32.0)),
        ),
        'push': (
            (0x486ED0, (2.8, 3.2, 7.0, 7.2, 2.0)),
            (0x486EE4, (19.0, 21.0, 45.0, 51.4, 1.55)),
        ),
        'twist': (
            (0x486F00, (3.4, 3.3, 3.1, 3.0, 8.0)),
            (0x486F14, (12.7, 13.5, 16.0, 16.0, 24.0)),
        ),
        'lift': (
            (0x4F8760, (0.08, -0.08)),
        ),
        'drag': (
            (0x4F8768, (-0.0085, -0.0045)),
        ),
        'pull': (
            (0x4F8770, (0.3, -0.002)),
        ),
    },
    'tower_04_top': {
        'speed': (
            (0x486E10, (0.8, 0.8, 0.8, 1.9, 2.1, 1.8, 2.0, 2.2)),
        ),
        'gravity': (
            (0x486E30, (-0.01, -0.011, -0.012, -0.12, -0.13, -0.15, -0.1,
                       -0.09)),
        ),
        'spin': (
            (0x486E50, (0.015, 0.017, 0.016, 0.52, 0.55, 0.6, 0.45, 0.5)),
        ),
        'slide': (
            (0x4F874C, (40.0, 0.45, -0.02)),
        ),
    },
    'tank_07_h': {
        'speed': (
            (0x4877C0, (0.6, 1.7, 2.5, 3.5, 3.0, 4.2)),
        ),
        'spin': (
            (0x4877F0, (0.015, 0.2, 0.4, 0.4, 0.4, 0.3)),
        ),
    },
    'tank_07_f': {
        'speed': (
            (0x487710, (0.6, 0.7, 2.0, 3.5, 3.0, 4.2, 1.8)),
        ),
        'spin': (
            (0x487750, (0.015, 0.2, 0.4, 0.4, 0.4, 0.3, 0.2)),
        ),
    },
    'airplane': {
        'speed': (
            (0x487480, (1.3, 1.7, 1.0, 1.5, 3.0, 4.2, 2.8, 3.5)),
        ),
        'spin': (
            (0x4874C0, (0.2, 0.2, 0.4, 0.4, 0.4, 0.3, 1.1, 1.5)),
        ),
        'angle': (
            (0x487500, (0.0, 0.0, 0.0, 0.23561944, -1.2217305, 0.0, 0.0, 0.0)),
        ),
    },
    'car_12': {
        'speed': (
            (0x48EC10, (0.89, 0.95, 0.91, 1.01, 0.96, 0.9, 0.97, 1.02)),
        ),
        'gravity': (
            (0x48EC30, (-0.1, -0.08, -0.095, -0.056, -0.063, -0.06, -0.088,
                       -0.079)),
        ),
        'spin': (
            (0x48EC50, (0.2, 0.3, 0.38, 0.35, 0.7, 0.1, 0.7, 0.7)),
        ),
    },
    'street_light': {
        'speed': (
            (0x486670, (3.0, 0.2, 0.2, 0.3, 0.5, 0.5, 0.4)),
        ),
        'spin': (
            (0x4866B0, (0.025, 0.3, 0.5, 0.4, 0.55, 0.6, 0.3)),
        ),
        'topple': (
            (0x4F8694, (-0.000235,)),
        ),
    },
}


def number_family(family):
    """The two itif families share one set of numbers."""
    return 'itif' if family.startswith('itif') else family


def first_copy(family, name):
    names, values = PIECES[name]
    if family == 'tree_12':
        return TREE_12_FIRST_COPY
    choice = FIRST_COPY.get(family)
    return len(names.split()) if choice is None else values[choice]
