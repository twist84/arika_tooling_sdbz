"""Do the documents name files and headings that are there?"""
from pathlib import Path
import re
import unittest

TOP = Path(__file__).resolve().parents[1]
DOCUMENTS = sorted(
    path for folder in ('', 'docs', 'research', 'arika-py', 'arika-rs',
                        'elf_tooling')
    for path in ((TOP / folder).rglob('*.md') if folder else (
        TOP.glob('*.md')))
    if not {'node_modules', 'target'} & set(path.parts))


def anchors(path):
    """What GitHub makes of the headings."""
    text = re.sub(r'^```.*?^```', '', path.read_text('utf-8'),
                  flags=re.M | re.S)
    return {re.sub(r'\s', '-', re.sub(r'[^\w\s-]', '', title.lower()).strip())
            for title in re.findall(r'^#+\s+(.+?)\s*$', text, re.M)}


class c_document_tests(unittest.TestCase):
    def test_links_lead_somewhere(self):
        for path in DOCUMENTS:
            for link in re.findall(r'\]\(([^)\s]+)\)', path.read_text('utf-8')):
                if re.match(r'\w+:', link):
                    continue
                name, _, heading = link.partition('#')
                goal = (path.parent / name).resolve() if name else path
                with self.subTest(document=str(path.relative_to(TOP)),
                                  link=link):
                    self.assertTrue(goal.exists())
                    if heading:
                        self.assertIn(heading, anchors(goal))

    def test_the_index_has_every_note(self):
        index = (TOP / 'research/README.md').read_text('utf-8')
        for path in (TOP / 'research').glob('*.md'):
            if path.name != 'README.md':
                self.assertIn('(%s)' % path.name, index)

    def test_code_names_notes_that_are_there(self):
        for path in (*(TOP / 'arika').rglob('*.py'),
                     *(TOP / 'tests').glob('*.py')):
            for name in re.findall(r'\b(?:research|docs)/[\w/.-]+\.md\b',
                                   path.read_text('utf-8-sig')):
                with self.subTest(file=path.name):
                    self.assertTrue((TOP / name).exists(), name)


if __name__ == '__main__':
    unittest.main()
