import json
import re
import tempfile
import unittest
from pathlib import Path
import sync


class TranslationTests(unittest.TestCase):
    def test_manual_cache(self):
        t = sync.Translator({'Task board': '任务看板'})
        self.assertEqual(t.translate('Task   board'), '任务看板')

    def test_identifiers_never_reach_model(self):
        t = sync.Translator({})
        inputs = []
        def fake(s):
            inputs.append(s)
            return '中文'
        t.engine = fake
        text = 'Use `$lean-build` with API and /caveman status or https://example.com/test.'
        value = t.translate(text)
        for token in ['`$lean-build`', 'API', '/caveman status', 'https://example.com/test.']:
            self.assertIn(token, value)
            self.assertTrue(all(token not in s for s in inputs))

    def test_failed_translation_does_not_enter_cache(self):
        t = sync.Translator({})
        t.engine = lambda s: s
        with self.assertRaises(ValueError):
            t.translate('Brand new setting')
        self.assertEqual(t.cache, {})

    def test_only_display_keys_change(self):
        t = sync.Translator({'Task board': '任务看板'})
        source = {'description': 'Task board', 'name': 'Task board', 'title': 'Task board',
                  'default': 'Task board', 'command': 'Task board', 'enum': ['Task board'],
                  'properties': {'ledger': {'title': 'Task board', 'default': True}}}
        result = sync.json_translate(source, t)
        self.assertEqual(result['description'], '任务看板')
        self.assertEqual(result['properties']['ledger'], {'title': '任务看板', 'default': True})
        for key in ['name', 'default', 'command', 'enum']:
            self.assertEqual(result[key], source[key])

    def test_metadata_only_and_marketplace_channel(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/'.codex-plugin').mkdir()
            (root/'skills/demo').mkdir(parents=True)
            manifest = {'name':'demo', 'version':'1.0.0', 'description':'Task board', 'hooks':'./hooks/original.json'}
            (root/'.codex-plugin/plugin.json').write_text(json.dumps(manifest), encoding='utf-8')
            body = '\n# Hello\n\nNever change runtime instructions.\n'
            (root/'skills/demo/SKILL.md').write_text('---\nname: demo\ndescription: >\n  Task\n  board\ncontext: fork\n---\n'+body, encoding='utf-8')
            config={'plugin':'demo','mirror_url':'https://github.com/owner/demo.git','display_name':'Demo 中文','upstream_urls':['https://github.com/original/demo.git']}
            sync.localize(root,sync.Translator({'Task board':'任务看板'}),config,'1.0.0+zh.1')
            skill=(root/'skills/demo/SKILL.md').read_text(encoding='utf-8')
            self.assertEqual(skill.split('\n---\n',1)[1],body)
            self.assertIn('context: fork',skill)
            data=json.loads((root/'.codex-plugin/plugin.json').read_text(encoding='utf-8'))
            self.assertEqual(data['hooks'],manifest['hooks'])
            self.assertEqual(data['version'],'1.0.0+zh.1')
            market=json.loads((root/'.agents/plugins/marketplace.json').read_text(encoding='utf-8'))
            self.assertEqual(market['plugins'][0]['source']['url'],config['mirror_url'])

    def test_generated_package_is_valid(self):
        root=sync.ROOT
        data=json.loads((root/'.codex-plugin/plugin.json').read_text(encoding='utf-8'))
        self.assertIn('skills',data)
        self.assertTrue((root/data['skills']).is_dir())
        for file in root.glob('skills/*/SKILL.md'):
            content=file.read_text(encoding='utf-8')
            header,body=content.split('\n---\n',1)
            self.assertRegex(header,r'(?m)^name: [a-z][a-z0-9-]*$')
            self.assertRegex(header,r'(?m)^description:')
            self.assertTrue(body.strip())
        for file in root.glob('.*plugin/*.json'):
            json.loads(file.read_text(encoding='utf-8'))


if __name__=='__main__':
    unittest.main()
