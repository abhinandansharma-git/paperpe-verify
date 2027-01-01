"""Reproducible Kaggle notebook. No network access or accelerator in the notebook."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from decimal import Decimal

SLUG = 'how-historical-eps-revisions-can-distort-backtests'
REF = 'paperpe/' + SLUG
DATA = 'paperpe/paperpe-verify-annual-eps'
TITLE = 'How Historical EPS Revisions Can Distort Backtests'


def cells(rows):
    def md(s):
        return dict(cell_type='markdown', metadata={}, source=s.splitlines(True))
    def code(s):
        return dict(cell_type='code', execution_count=None, outputs=[], metadata={}, source=s.splitlines(True))
    return [
        md(f"""# {TITLE}
A fiscal year can have more than one diluted earnings figure. Can a model built in January 2019 use a filing published in October 2020?

This snapshot has **{len(rows):,} annual comparisons** and **{sum(Decimal(r[5])!=Decimal(r[9]) for r in rows)} differing pairs**. Run the cells to recompute from the attached panel. The sample uses current tickers and selected surviving companies. It cannot estimate an error rate for the market."""),
        code("""from pathlib import Path
import csv
from decimal import Decimal as D
from collections import Counter

paths = (list(Path('/kaggle/input').rglob('panel.csv')) if Path('/kaggle/input').is_dir()
         else [p for p in [Path('research/panel.csv'), Path('panel.csv')] if p.is_file()])
assert len(paths) == 1, 'Attach only the PaperPe annual EPS dataset'
with paths[0].open(encoding='utf-8-sig', newline='') as f:
    panel = list(csv.DictReader(f))
keys = [(r['cik'],r['start'],r['end']) for r in panel]
assert len(keys) == len(set(keys))
changed = [r for r in panel if D(r['earlier_usd_per_share']) != D(r['later_usd_per_share'])]
print(len(changed), 'of', len(panel), 'pairs differ')
print('Companies with differences:', len(set(r['cik'] for r in changed)))
print(Counter(r['issuer_label'] for r in changed).most_common(10))"""),
        md("""## Replay one decision
Use a strict prior-day cutoff because the data have dates without timestamps. Matching a year alone leaks later information. Open both SEC links to inspect the disclosures."""),
        code("""apple, = [r for r in panel if r['cik']=='0000320193' and r['end']=='2018-09-29']
cutoff = '2019-01-02'
for side in ('earlier','later'):
    filed = apple[side+'_filed']
    print(filed, apple[side+'_usd_per_share'], 'available before cutoff?', filed < cutoff)
    print(apple[side+'_link'])
assert apple['earlier_filed'] < cutoff < apple['later_filed']"""),
        md("""## Reconcile units
Apple describes its four-for-one split in its [2020 annual report](https://www.sec.gov/Archives/edgar/data/320193/000032019320000096/aapl-20200926.htm). Use a fictional pre-split price of USD 100 to isolate the unit problem. Compare earnings yields with and without a matching price adjustment."""),
        code("""early, late = (D(apple[s+'_usd_per_share']) for s in ('earlier','later'))
price = D(100)
for label, value in [('Original units',early/price), ('Mixed units',late/price),
                     ('Both split adjusted',late/(price/4))]:
    print(label, format(value, '.2%'))
print('EPS rounding gap:', abs(early/4-late))"""),
        md("""## Interpretation
A split can change reported EPS without changing the business. A later filing cannot by itself establish what was known earlier. These endpoints omit intervening versions and earlier releases. For another issuer, inspect its own disclosures before using any split factor.

[Browse the filing pairs](https://abhinandansharma-git.github.io/paperpe-verify/) · [Illustrated example and optional business study](https://paperpe.in/verify?utm_source=notebook&utm_campaign=verify19). No data upload or payment.""")]


def write(folder):
    from publish import ROOT, read
    items = cells(read(ROOT/'panel.csv'))
    book = dict(nbformat=4,nbformat_minor=4,cells=items,metadata={
        'kernelspec':dict(name='python3',language='python',display_name='Python 3')})
    meta = dict(id=REF,title=TITLE,code_file=SLUG+'.ipynb',language='python',
                kernel_type='notebook',is_private=False,enable_gpu=False,enable_internet=False,
                dataset_sources=[DATA],competition_sources=[],kernel_sources=[])
    for name, content in [(meta['code_file'],book),('kernel-metadata.json',meta)]:
        (folder/name).write_text(json.dumps(content,indent=1,ensure_ascii=False)+'\n',encoding='utf8')
    return items


def archive():
    with TemporaryDirectory() as d:
        write(Path(d))
        Path('backtest-eps.ipynb').write_bytes((Path(d)/(SLUG+'.ipynb')).read_bytes())


def signature(items):
    return [(c['cell_type'], ''.join(c['source']).strip()) for c in items]


def matches(api, expected):
    with TemporaryDirectory() as d:
        api.kernels_pull(REF, d, metadata=True, quiet=True)
        folder = Path(d)
        info = json.loads((folder/'kernel-metadata.json').read_text(encoding='utf8'))
        if info.get('is_private') not in (False,'false') or info['id'] != REF:
            raise ValueError('Unexpected ownership or visibility')
        path, = folder.glob('*.ipynb')
        got = json.loads(path.read_text(encoding='utf8'))['cells']
        if not got or TITLE not in ''.join(got[0]['source']):
            raise ValueError('Unrecognised notebook')
        return signature(got)==signature(expected)


def sync(api):
    with TemporaryDirectory() as d:
        expected = write(Path(d))
        existing = list(api.kernels_list(mine=True, page_size=20) or [])
        print('Account listing', len(existing), 'matching title',sum(getattr(k,'title','')==TITLE for k in existing))
        if any(k.ref==REF for k in existing):
            if matches(api,expected):
                print('Published notebook matches. No write.')
                return
        elif any(getattr(k,'title','')==TITLE or SLUG in str(k.ref) for k in existing):
            raise RuntimeError('Review existing notebooks before initial publication')
        try:
            result = api.kernels_push(d, no_run=True)
        except Exception as exc:
            if getattr(getattr(exc,'response',None),'status_code',None)!=403:
                raise
            message = 'Kaggle refused notebook publication (403). Use the GitHub notebook linked from the dataset. Check account verification.'
            print('::warning::'+message)
            import os
            if os.getenv('GITHUB_STEP_SUMMARY'):
                with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf8') as summary:
                    summary.write(message+'\n')
            return
        if not result or result.error or result.invalidDatasetSources:
            raise RuntimeError('Kaggle notebook publication declined')
        for wait in (5,15,30,60):
            sleep(wait)
            try:
                if matches(api, expected):
                    print('Public notebook verified',REF)
                    return
            except Exception as error:
                print('Awaiting indexing', type(error).__name__)
        raise RuntimeError('Notebook verification pending')


if __name__=='__main__':
    from kaggle import api
    try:
        sync(api)
    except Exception as exc:
        import traceback
        import re
        response = getattr(exc,'response',None)
        if response is not None:
            print('Kaggle HTTP',response.status_code)
            try:
                msg=response.json().get('message','')
                if isinstance(msg,str):
                    print('API message:', re.sub(r'[A-Za-z0-9_.:/+=-]{22,}', '[removed]', msg[:220]).replace('::',' '))
            except ValueError:
                print('Non-JSON response')
        print('Notebook check failed',type(exc).__name__,getattr(exc,'status_code',None),
              [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename.endswith('study_notebook.py')])
        raise SystemExit(1)
