"""Reformat the approved S2 workbook from saved values. No models are fitted."""
import argparse
import csv
from decimal import Decimal
import hashlib
from pathlib import Path
import re
import io
import subprocess
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
from zipfile import ZipFile

BASE_COMMIT = '82f2fadba00b08c9240c46f514d0aa84cac763b4'
BASE_HASH = 'bb6b6c9ab5c42a0ed9898976c562ce795b8376656d3a55fb83960557d8aed4a0'
ROWS = re.compile(r'<row r="(\d+)"[^>]*>.*?</row>')
CELLS = re.compile(r'<c r="([A-Z]+\d+)"[^>]*>.*?</c>')


def text(value):
    return ''.join(ET.fromstring(value).itertext())


def row(number, values, height=19):
    cells = []
    for col, (style, value, numeric) in zip('ABCDEFGHI', values):
        body = f'<v>{escape(value)}</v>' if numeric else f'<is><t>{escape(value)}</t></is>'
        kind = 'n' if numeric else 'inlineStr'
        cells.append(f'<c r="{col}{number}" s="{style}" t="{kind}">{body}</c>')
    return f'<row r="{number}" ht="{height}" customHeight="1">' + ''.join(cells) + '</row>'


def words(number, values, style=18, height=36):
    return row(number, [(style, v, False) for v in values], height)


def relabel(xml, address, label):
    def edit(match):
        if match[1] != address:
            return match[0]
        changed, n = re.subn(r'(?<=<t>).*?(?=</t>)', lambda _: escape(label), match[0])
        assert n == 1, address
        return changed
    assert any(m[1] == address for m in CELLS.finditer(xml)), address
    return CELLS.sub(edit, xml)


def add_merge(xml, refs):
    xml = re.sub(r'<mergeCells count="(\d+)">', lambda m: f'<mergeCells count="{int(m[1])+len(refs)}">', xml)
    return xml.replace('</mergeCells>', ''.join(f'<mergeCell ref="{x}"/>' for x in refs) + '</mergeCells>')


def numeric(value):
    return Decimal(value)


def matches(a, b):
    # The XLSX writer and CSV serialize identical doubles with different final digits.
    a, b = numeric(a), numeric(b)
    assert abs(a-b) <= Decimal('1e-14') * max(abs(a), abs(b)), (a,b)


def load(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def rework_n(xml, results):
    old_rows = {int(m[1]): m[0] for m in ROWS.finditer(xml)}
    old = {m[1]: text(m[0]) for m in CELLS.finditer(xml)}
    additive = {(v['metric'],v['cov']):v for v in load(results/'verified_models.csv')
                if v['test']=='balanced additive'}
    interaction = {v['covariance']:v for v in load(results/'C4_regression_models.csv')
                   if v['measure']=='MDD' and v['specification']=='B' and v['diagnostic']=='False'}
    block = [words(40,['Panel N1. Artist-balanced dependency models: genre tests'],20,30),
             words(41,['Measure','Model','Covariance estimator','F','Numerator df','Denominator df','p'])]
    specs = [('MDD','M1 (additive)',42),('MDD','M2 (interaction)',49),('MHD','M1 (additive)',44)]
    for index,(measure,model,start) in enumerate(specs):
        for j,cov in enumerate(['HC3','CR1']):
            r=start+j
            if model.startswith('M1'):
                saved=additive[measure,cov]
                f,df1,df2,p = (old[f'{col}{r}'] for col in 'CDEF')
                expected=[saved[k] for k in ['F','df_num','df_denom','p']]
                if measure=='MHD':
                    assert [f,p]==[old[f'D{51+j}'],old[f'E{51+j}']]
            else:
                saved=interaction[cov]
                f,p = (old[f'{col}{r}'] for col in 'DE')
                df1,df2=(saved[k] for k in ('genre_df_num','genre_df_denom'))
                expected=[saved['genre_'+k] for k in ['F','df_num','df_denom','p']]
            for a,b in zip([f,df1,df2,p],expected):
                matches(a,b)
            block.append(row(42+2*index+j,[(19,measure,False),(19,model,False),(19,cov,False),
                (12,f,True),(14,df1,True),(14,df2,True),(13,p,True)]))
    center=interaction['HC3']['length_center']
    assert center==interaction['CR1']['length_center']
    block.extend([words(48,[f'M1: omnibus genre tests. M2: genre tests at the centering value ({float(center):.3f} tokens). The M2 rows do not test the joint interaction terms.'],19,30),
                  words(50,['Panel N2. Artist-balanced additive M1: Rap–Pop contrasts'],20,30),
                  words(51,['Measure','Model','Covariance estimator','Estimate','SE','Adjusted p (6)'])])
    for i in range(4):
        r=42+i
        measure,cov,estimate,se,p=(old[f'{col}{r}'] for col in 'ABGHI')
        for a,k in zip([estimate,se,p],['RapPop','SE','p_RapPop_Bonf6']):
            matches(a,additive[measure,cov][k])
        block.append(row(52+i,[(19,measure,False),(19,'M1 (additive)',False),(19,cov,False),
                               (12,estimate,True),(12,se,True),(13,p,True)]))
    def move(match):
        n=int(match[1])
        if n<40: return match[0]
        if n==40: return ''.join(block)
        if n<54: return ''
        return re.sub(r'(\br="[A-Z]*)'+str(n)+r'"',lambda m:m[1]+str(n+2)+'"',match[0])
    xml=ROWS.sub(move,xml).replace('A1:I178','A1:I180')
    def merge(m):
        n=int(m[1])
        if n==47: n=50
        elif n>=54: n+=2
        return f'<mergeCell ref="A{n}:I{n}"/>'
    xml=re.sub(r'<mergeCell ref="A(\d+):I\1"/>',merge,xml)
    # This row already has no results. Identify the intentional cross-panel repeat.
    xml=ROWS.sub(lambda m: words(180,['Adjusted p-values use six Rap contrasts per model and covariance estimator. The artist-balanced Rap–Pop result also appears in Panel N2.'],19,30) if int(m[1])==180 else m[0],xml)
    return add_merge(xml,['A48:I48','A180:I180'])


def rework_c(xml):
    source = {m[1]:m[0] for m in CELLS.finditer(xml)}
    # Move the existing numeric cells, retaining their exact stored values and styles.
    moves = {
        **{f'{col}{r}':f'{new}{r}' for r in (34,35)
           for col,new in zip('BCDEF','CDEFG')},
        **{f'{col}40':f'{col}36' for col in 'CDEF'},
    }
    moved_xml = {dest:source[origin].replace(f'r="{origin}"',f'r="{dest}"',1)
                 for origin,dest in moves.items()}
    new_rows = {33:words(33,['Measure','Covariance estimator','Interaction F','Numerator df',
                              'Denominator df','p','R²']),
                37:words(37,['Joint tests of the genre × line-length terms. The MHD test is diagnostic. '
                             'R² describes the model fit and is shown where originally reported.'],19,30)}
    for r, measure, cov in [(34,'MDD','HC3'),(35,'MHD','HC3'),(36,'MDD','CR1')]:
        blank = words(r,[measure,cov],19,19)
        values = ''.join(moved_xml[f'{col}{r}'] for col in ('CDEFG' if r!=36 else 'CDEF'))
        new_rows[r]=blank.replace('</row>',values+'</row>')
    xml=ROWS.sub(lambda m:new_rows.get(int(m[1]),'' if 38<=int(m[1])<=40 else m[0]),xml)
    assert xml.count('<mergeCell ref="A38:K38"/>')==1
    xml=xml.replace('<mergeCell ref="A38:K38"/>','<mergeCell ref="A37:K37"/>')
    return xml,moves


def local_note(xml, number, end, wording):
    assert len([m for m in ROWS.finditer(xml) if int(m[1])==number])==1
    xml=ROWS.sub(lambda m:words(number,[wording],19,30)
                 if int(m[1])==number else m[0],xml)
    return add_merge(xml,[f'A{number}:{end}{number}'])


def numeric_cells(xml):
    return {m[1]:m[0] for m in CELLS.finditer(xml) if '<v>' in m[0]}


# Navigation follows the manuscript's questions. Existing result tabs and IDs stay stable.
GUIDE = [
    ('Primary models', [
        ('A5','Compare genre-only effects across all eight measures.'),
        ('A18','Compare M0 and M1 for MDD and MHD, including length coefficients.'),
        ('A31','Find joint genre × line-length tests under HC3 and the MDD test under CR1.'),
        ('A42','Find the M1 Rap contrasts and simultaneous intervals.'),
    ]),
    ('MDD interaction', [
        ('A1','Find the MDD slope for each genre.'),
        ('A19','Find fitted MDD at representative line lengths.'),
        ('A50','Compare fitted genre values at 8 and 9 tokens. Compare Rap contrasts with Panel P1.'),
        ('A138','Compare genre slopes and their adjusted p-values.'),
    ]),
    ('Aggregation sensitivity', [
        ('A1','Check singleton exclusions overall and by genre.'),
        ('A13','Compare equal-line and pooled outcome summaries.'),
        ('A18','Compare genre tests across aggregation and length definitions.'),
        ('A37','Compare joint MDD interaction tests across those definitions.'),
    ]),
    ('Artist and temporal sensitivity', [
        ('A1','Compare unweighted and artist-balanced genre-only tests for all eight measures.'),
        ('A21','Compare genre-only and ceremony-year-adjusted tests for all eight measures.'),
        ('A40','Find artist-balanced M1 omnibus and M2 conditional genre tests.'),
        ('A50','Find the artist-balanced additive Rap–Pop contrasts.'),
        ('A56','Find ceremony-year-adjusted dependency models with line length.'),
        ('A67','Find adjusted MDD Rap contrasts at 8 and 9 tokens. Panel G gives the reference model.'),
        ('A142','Find adjusted additive MHD Rap contrasts.'),
    ]),
    ('Additional diagnostics', [
        ('A1','Check the leverage of the unusually long Reggae observation.'),
        ('A5','Check the HC3 fit after omitting that observation.'),
        ('A10','Check the MHD genre × line-length interaction diagnostic.'),
    ]),
]


def write_contents(book, result_xml):
    from zipfile import ZIP_DEFLATED, ZipInfo
    ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    sheet_type = 'application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml'
    rows = [words(1,['Supplementary Table S2 | Contents'],20,30),
            words(2,['Start with the primary models, then follow the interaction results and sensitivity checks.'],19,22),
            words(3,['Select a panel title to jump to the result. HC3 and CR1 identify the covariance estimator.'],19,22),
            words(4,['Worksheet','Panel title (click to open)','Analytical purpose'])]
    links = []
    section_rows = []
    n=4
    for (sheet, panels), xml in zip(GUIDE, result_xml, strict=True):
        cells={m[1]:text(m[0]) for m in CELLS.finditer(xml)}
        n+=1
        section_rows.append(n)
        rows.append(words(n,[sheet],20,22))
        for address, purpose in panels:
            n+=1
            title=cells[address]
            assert title.startswith('Panel ')
            rows.append(row(n,[(19,'',False),(19,title,False),(19,purpose,False)],22))
            links.append(f'<hyperlink ref="B{n}" location="{escape(chr(39)+sheet+chr(39)+"!"+address)}"/>')
    merges=[1,2,3,*section_rows]
    columns=''.join(f'<col min="{i}" max="{i}" width="{width}" customWidth="1"/>'
                    for i,width in enumerate([13,84,86],1))
    contents=(f'<worksheet xmlns="{ns}"><dimension ref="A1:C{n}"/>'
              '<sheetViews><sheetView showGridLines="0" workbookViewId="0">'
              '<pane ySplit="4" topLeftCell="A5" activePane="bottomLeft" state="frozen"/>'
              '<selection pane="bottomLeft" activeCell="B6" sqref="B6"/></sheetView></sheetViews>'
              f'<sheetFormatPr defaultRowHeight="15"/><cols>{columns}</cols>'
              f'<sheetData>{"".join(rows)}</sheetData><mergeCells count="{len(merges)}">'
              + ''.join(f'<mergeCell ref="A{r}:C{r}"/>' for r in merges)
              + f'</mergeCells><hyperlinks>{"".join(links)}</hyperlinks></worksheet>')
    ET.fromstring(contents)
    tmp=book.with_suffix('.tmp')
    changes={
        'xl/workbook.xml':('<sheets>',f'<bookViews><workbookView activeTab="0"/></bookViews><sheets><sheet xmlns:r="{rel}" name="Contents" sheetId="6" state="visible" r:id="rId8"/>'),
        'xl/_rels/workbook.xml.rels':('</Relationships>',f'<Relationship Type="{rel}/worksheet" Target="/xl/worksheets/sheet6.xml" Id="rId8"/></Relationships>'),
        '[Content_Types].xml':('</Types>',f'<Override PartName="/xl/worksheets/sheet6.xml" ContentType="{sheet_type}"/></Types>'),
    }
    with ZipFile(book) as source, ZipFile(tmp,'w') as destination:
        for entry in source.infolist():
            content=source.read(entry)
            if entry.filename in changes:
                before,after=changes[entry.filename]
                assert content.count(before.encode())==1
                content=content.replace(before.encode(),after.encode())
                ET.fromstring(content)
            destination.writestr(entry,content)
        destination.writestr(ZipInfo('xl/worksheets/sheet6.xml'),contents,compress_type=ZIP_DEFLATED)
    with ZipFile(book) as source, ZipFile(tmp) as final:
        assert final.testzip() is None
        assert all(final.read(name)==source.read(name) for name in source.namelist() if name not in changes)
    tmp.replace(book)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,help='Path for a separate rebuilt workbook')
    args=parser.parse_args()
    repository=Path(__file__).resolve().parents[2]
    canonical=repository/'supplementary/Supplementary_Table_S2.xlsx'
    revised=args.output
    if revised.resolve()==canonical.resolve():
        parser.error('Choose an output path outside the canonical workbook')
    approved=subprocess.check_output(
        ['git','-C',str(repository),'show',f'{BASE_COMMIT}:supplementary/Supplementary_Table_S2.xlsx'])
    assert hashlib.sha256(approved).hexdigest()==BASE_HASH
    results=repository/'code/analysis/revision/results'
    revised.parent.mkdir(parents=True,exist_ok=True)
    labels={
        1:{'C20':'Covariance','F20':'Numerator df','G20':'Denominator df',
           'A31':'Panel C. Joint genre × line-length interaction tests'},
        2:{'D2':'SE','E20':'SE','F51':'SE','E139':'SE'},
        3:{'E19':'Genre F','A18':'Panel K1. Aggregation and eligible-length sensitivity: genre tests',
           'A37':'Panel K2. Joint MDD genre × line-length interaction tests',
           'C38':'Interaction F'},
        4:{'D57':'Genre F','G57':'Genre test','F68':'SE','E143':'SE',
           'A67':'Panel P1. Conditional MDD Rap contrasts at 8 and 9 tokens',
           'A142':'Panel P2. Additive MHD Rap contrasts'},
        5:{'A1':'Panel Q1. Reggae observation 7.7.1','A5':'Panel Q2. HC3 fit omitting 7.7.1',
           'B11':'Covariance','D11':'Numerator df','E11':'Denominator df','F11':'p'},
    }
    with ZipFile(io.BytesIO(approved)) as old, ZipFile(revised,'w') as new:
        for entry in old.infolist():
            data=old.read(entry)
            found=re.fullmatch(r'xl/worksheets/sheet([1-5]).xml',entry.filename)
            if found:
                k=int(found[1]); original=xml=data.decode()
                if k==4:
                    xml=rework_n(xml,results)
                for address,label in labels[k].items():
                    xml=relabel(xml,address,label)
                if k==1:
                    xml,c_moves=rework_c(xml)
                if k==3:
                    xml=local_note(xml,36,'F','MDD rows test genre terms at the mean of the specified length covariate. MHD rows are additive omnibus genre tests.')
                    xml=local_note(xml,47,'F','These rows test the joint MDD genre × line-length interaction. Panel K1 reports the genre tests.')
                if k==4:
                    xml=local_note(xml,66,'I','M1 rows report omnibus genre tests. M2 rows test genre terms at mean line length, separately from the joint interaction.')
                    xml=local_note(xml,141,'I','Contrasts are evaluated separately at 8 and 9 tokens. Adjusted p-values use 21 genre comparisons per length.')
                ET.fromstring(xml)
                expected=numeric_cells(original)
                actual=numeric_cells(xml)
                if k==1:
                    expected={c_moves.get(a,a):c.replace(f'r="{a}"',f'r="{c_moves.get(a,a)}"',1)
                              for a,c in expected.items()}
                if k==4:
                    expected={a:c for a,c in expected.items() if not 40<=int(re.search(r'\d+',a)[0])<=53}
                    expected={re.sub(r'\d+',lambda m:str(int(m[0])+2) if int(m[0])>=54 else m[0],a):
                        re.sub(r'(\br="[A-Z]+)(\d+)"',lambda m:m[1]+str(int(m[2])+2)+'"' if int(m[2])>=54 else m[0],c)
                        for a,c in expected.items()}
                    actual={a:c for a,c in actual.items() if not 40<=int(re.search(r'\d+',a)[0])<=55}
                assert expected==actual, f'Unexpected numeric or number-style change on sheet {k}'
                data=xml.encode()
            new.writestr(entry,data)
    with ZipFile(revised) as z:
        assert z.testzip() is None
        sheets=[z.read(f'xl/worksheets/sheet{i}.xml').decode() for i in range(1,6)]
    write_contents(revised,sheets)
    print(hashlib.sha256(revised.read_bytes()).hexdigest(),revised.resolve())


if __name__=='__main__':
    main()
