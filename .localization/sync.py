"""Follow upstream, localize display metadata only, then publish one atomic snapshot."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
META = ROOT / '.localization'
TEXT_KEYS = {'description', 'shortDescription', 'longDescription', 'defaultPrompt',
             'statusMessage', 'title', 'display_name', 'short_description', 'default_prompt'}
PROTECTED = re.compile(r'`[^`]+`|https?://[^\s<>"）]+|\$\{[^}]+\}|\$[\w:-]+|(?:~/|%APPDATA%)[^\s,）]+|(?<!\w)/[a-z][\w-]*(?: (?:lite|full|ultra|off|wenyan|status))?|\b[A-Z][A-Z0-9_]+\b|\b(?:Ponytail|Caveman|caveman|ponytail|GitHub|Claude Code|OpenCode|Codex|Gemini|Conventional Commits|cavemem|ultracave|megacave)\b')


def run(*args, **kw):
    return subprocess.check_output(args, cwd=ROOT, text=True, **kw).strip()


def norm(s):
    return re.sub(r'\s+', ' ', s).strip()


class Translator:
    def __init__(self, cache):
        self.cache = cache
        self.engine = None

    def translate(self, text):
        key = norm(text)
        if not re.search('[A-Za-z]', key):
            return text
        if key in self.cache:
            return self.cache[key]
        if self.engine is None:
            import argostranslate.package as package
            import argostranslate.translate as translate
            if not any(p.from_code == 'en' and p.to_code == 'zh' for p in package.get_installed_packages()):
                package.update_package_index()
                model = next(p for p in package.get_available_packages() if p.from_code == 'en' and p.to_code == 'zh')
                package.install_from_path(model.download())
            self.engine = lambda s: translate.translate(s, 'en', 'zh')
        # Translate only prose fragments. Identifiers never go through the model.
        fragments, last = [], 0
        for match in PROTECTED.finditer(key):
            fragments.extend([self.prose(key[last:match.start()]), match.group()])
            last = match.end()
        fragments.append(self.prose(key[last:]))
        result = ''.join(fragments)
        if not re.search('[\u4e00-\u9fff]', result):
            if PROTECTED.fullmatch(key):
                result = key
            else:
                raise ValueError('Translation produced no Chinese: ' + key)
        self.cache[key] = result
        return result

    def prose(self, text):
        if not re.search('[A-Za-z]', text):
            return text
        left = text[:len(text)-len(text.lstrip())]
        right = text[len(text.rstrip()):]
        return left + self.engine(text.strip()) + right


def json_translate(value, translator, key=''):
    if isinstance(value, dict):
        return {k: json_translate(v, translator, k) for k, v in value.items()}
    if isinstance(value, list):
        return [json_translate(v, translator, key) for v in value]
    if isinstance(value, str) and key in TEXT_KEYS:
        return translator.translate(value)
    return value


def localize(root, translator, config, version):
    files = set(root.glob('.*plugin/*.json')) | set(root.glob('.agents/plugins/*.json')) | set(root.glob('.github/plugin/*.json')) | set(root.glob('hooks/*.json'))
    for file in sorted(files):
        data = json.loads(file.read_text(encoding='utf-8'))
        data = json_translate(data, translator)
        file.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for file in root.glob('skills/*/SKILL.md'):
        content = file.read_text(encoding='utf-8')
        header, body = content.split('\n---\n', 1)
        pattern = r'^description:[ \t]*([^\n]*(?:\n[ \t]+[^\n]*)*)'
        def replace(match):
            original = re.sub(r'^[>|][-+]?[ \t]*', '', match[1])
            return 'description: ' + json.dumps(translator.translate(norm(original)), ensure_ascii=False)
        file.write_text(re.sub(pattern, replace, header, flags=re.M) + '\n---\n' + body, encoding='utf-8')
    for file in [*root.glob('skills/*/agents/openai.yaml'), *root.glob('commands/*.toml')]:
        content = file.read_text(encoding='utf-8')
        for key in ['display_name', 'short_description', 'default_prompt', 'description']:
            pattern = rf'^(\s*{key}\s*[:=]\s*)("[^\n]*")$'
            content = re.sub(pattern, lambda m: m[1] + json.dumps(translator.translate(json.loads(m[2])), ensure_ascii=False), content, flags=re.M)
        file.write_text(content, encoding='utf-8')
    # Keep stable selectors but never let nested marketplace entries pull upstream again.
    market = {'name': config['plugin'], 'interface': {'displayName': config['display_name']}, 'plugins': [{
        'name': config['plugin'], 'source': {'source': 'url', 'url': config['mirror_url'], 'ref': 'main'},
        'policy': {'installation': 'AVAILABLE', 'authentication': 'ON_INSTALL'}, 'category': 'Productivity'}]}
    target = root / '.agents/plugins/marketplace.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(market, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    manifest = root / '.codex-plugin/plugin.json'
    data = json.loads(manifest.read_text(encoding='utf-8'))
    data.setdefault('interface', {})['displayName'] = config['display_name']
    data['version'] = version
    manifest.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    # All other marketplaces use local package sources; rewrite any explicit upstream Git URL.
    for file in files:
        if file.name == 'marketplace.json':
            text = file.read_text(encoding='utf-8')
            for url in config['upstream_urls']:
                text = text.replace(url, config['mirror_url'])
            file.write_text(text, encoding='utf-8')


def main():
    args = argparse.ArgumentParser()
    args.add_argument('--force', action='store_true')
    args.add_argument('--smoke-translator', action='store_true')
    options = args.parse_args()
    config = json.loads((META / 'config.json').read_text(encoding='utf-8'))
    cache = json.loads((META / 'translations.json').read_text(encoding='utf-8'))
    translator = Translator(cache)
    if options.smoke_translator:
        print(translator.translate('Automatically translate newly added settings.'))
        return
    run('git', 'fetch', '--no-tags', '--depth=1', config['upstream_urls'][0], config.get('ref', 'main'))
    sha = run('git', 'rev-parse', 'FETCH_HEAD')
    state_file = META / 'state.json'
    state = json.loads(state_file.read_text(encoding='utf-8')) if state_file.exists() else {}
    if sha == state.get('upstream_sha') and not options.force:
        print('Upstream unchanged; no publication needed.')
        return
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp) / 'source'
        stage.mkdir()
        archive = Path(temp) / 'upstream.tar'
        with archive.open(mode='wb') as stream:
            subprocess.run(['git', 'archive', sha], cwd=ROOT, stdout=stream, check=True)
        with tarfile.open(archive) as tar:
            tar.extractall(stage, filter='data')
        base_version = json.loads((stage / '.codex-plugin/plugin.json').read_text(encoding='utf-8'))['version'].split('+')[0]
        revision = state.get('revision', 0) + 1
        version = f'{base_version}{"." if "-" in base_version else "-"}zh.{revision}'
        localize(stage, translator, config, version)
        if config['plugin'] == 'caveman':
            # Use upstream's generator while its conformance workflow is still present.
            subprocess.run(['node', 'packages/cli/scripts/compile-registries.mjs'], cwd=stage, check=True)
            mirror = stage / 'plugins/caveman/skills'
            for target in mirror.glob('*/SKILL.md'):
                source = stage / 'skills' / target.parent.name / 'SKILL.md'
                if source.exists():
                    shutil.copy2(source, target)
            with zipfile.ZipFile(stage / 'dist/caveman.skill', 'w', zipfile.ZIP_DEFLATED) as archive:
                for source in sorted((stage / 'skills/caveman').rglob('*')):
                    if source.is_file() and '__pycache__' not in source.parts:
                        archive.write(source, source.relative_to(stage / 'skills'))
        # Upstream workflows must never run in the mirror. Publish only our controlled sync workflow.
        for name in ('dependabot.yml', 'dependabot.yaml'):
            (stage / '.github' / name).unlink(missing_ok=True)
        shutil.rmtree(stage / '.github/workflows', ignore_errors=True)
        (stage / '.github/workflows').mkdir(parents=True)
        shutil.copy2(META / 'sync.yml', stage / '.github/workflows/localize.yml')
        if (META / 'GUIDE.md').exists():
            shutil.copy2(META / 'GUIDE.md', stage / 'LOCALIZATION.md')
        for path in ROOT.iterdir():
            if path.name in {'.git', '.localization'}:
                continue
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path)
            else:
                path.unlink()
        for path in stage.iterdir():
            if path.name in {'.git', '.localization'}:
                raise ValueError('Upstream collides with reserved localization directory')
            shutil.move(str(path), ROOT / path.name)
        (META / 'translations.json').write_text(json.dumps(cache, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        state_file.write_text(json.dumps({'upstream_sha': sha, 'upstream_version': base_version, 'version': version, 'revision': revision}, indent=2) + '\n', encoding='utf-8')
        print(f'Localized {config["plugin"]}: {sha} -> {version}')


if __name__ == '__main__':
    main()
