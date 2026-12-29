#!/usr/bin/env python3
"""Export shop working records; validate evidence and calculate single-bend trials.
These are working records, not automatic manufacturing approval or CAD changes.
"""
import argparse, csv, datetime, html, json, math, re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'assets/workshop'

def load(name):return json.loads((DATA/name).read_text())
def number(value,name):
    if isinstance(value,bool)or not isinstance(value,(int,float))or not math.isfinite(value):raise ValueError(name+': finite numeric value required')
    return value

def bend_result(r):
    """A/B: outside free edge to virtual sharp-corner intersection, one bend only."""
    keys=['actual_t_mm','actual_ri_mm','flat_length_mm','outside_a_mm','outside_b_mm','inside_angle_deg']
    t,ri,flat,a,b,inside=[number(r.get(k),k)for k in keys]
    if min(t,flat,a,b)<=0 or ri<0 or not 0<inside<180:raise ValueError('invalid positive dimensions / inside angle')
    if r.get('bend_count')!=1 or isinstance(r.get('bend_count'),bool):raise ValueError('only one measured bend per coupon')
    if r.get('dimension_basis')!='outside_virtual_sharp':raise ValueError('outside A/B virtual-sharp datum required')
    angle=math.radians(180-inside);bd=a+b-flat;ba=2*(ri+t)*math.tan(angle/2)-bd;k=(ba/angle-ri)/t
    if ba<=0 or not 0<=k<=1:raise ValueError('measurements imply nonphysical BA/K; check datum, thickness, radius and angle')
    return dict(bend_rotation_deg=180-inside,bend_deduction_mm=bd,bend_allowance_mm=ba,K_ANSI=k)

SETUP=['material','batch','nominal_t_mm','machine_id','punch_id','die_id','die_v_mm','target_inside_angle_deg','process']
def calibrate(records):
    if not records:raise ValueError('no measured trial records')
    groups={};seen=set()
    for r in records:
        key=[]
        for field in SETUP:
            value=r.get(field)
            if value is None or value=='':raise ValueError('missing setup '+field)
            if field in ['nominal_t_mm','die_v_mm','target_inside_angle_deg']:
                if number(value,field)<=0:raise ValueError('positive '+field+' required')
            elif not isinstance(value,str)or not value.strip():raise ValueError(field+': text required')
            key.append(value)
        if not r.get('sample_id')or r['sample_id']in seen:raise ValueError('each sample needs a unique sample_id')
        seen.add(r['sample_id'])
        if not isinstance(r.get('evidence'),str)or not r['evidence'].strip():raise ValueError('sample measurement evidence required')
        result=bend_result(r);groups.setdefault(tuple(key),[]).append(result)
    out=[]
    for key,rs in groups.items():
        ks=[r['K_ANSI']for r in rs];out.append({'setup':dict(zip(SETUP,key)),'sample_count':len(rs),'K_mean':sum(ks)/len(ks),'K_min':min(ks),'K_max':max(ks),'minimum_sample_count_met':len(rs)>=3,'status':'待审核'if len(rs)>=3 else'样本不足','manufacturing_approved':False,'note':'统计候选值；须核实测厚度/R/角度与目标偏差、公差、工具、审核签名和适用范围后才能发布标定表。'})
    return out

def validate_review(review):
    template=load('drawing-checklist-v1.json');expected={i['id']for i in template['items']};items=review.get('items',[]);errors=[]
    if not all(isinstance(review.get(k),str)and review[k].strip()for k in ['project_id','release']):errors.append('project_id and release required')
    ids=[i.get('id')for i in items]
    if set(ids)!=expected or len(ids)!=len(expected):errors.append('must cover every unique checklist item')
    for r in items:
        state=r.get('result');id=r.get('id')
        if state not in template['status_values']:errors.append(str(id)+': invalid result')
        if state in ['未检查','不通过']:errors.append(str(id)+': '+state)
        if state=='通过'and not all(isinstance(r.get(k),str)and r[k].strip()for k in ['evidence','reviewer','reviewed_at']):errors.append(str(id)+': evidence/reviewer/date missing')
        if state=='不适用'and not all(isinstance(r.get(k),str)and r[k].strip()for k in ['na_reason','reviewer','reviewed_at']):errors.append(str(id)+': N/A reason/reviewer/date missing')
    return {'record_complete':not errors,'errors':errors,'manufacturing_acceptance':'not established by record validation'}

def write_csv(path,headers,rows):
    with path.open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(headers);w.writerows(rows)

def export(out,code,project_id=''):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',code):raise ValueError('ASCII release code required')
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    if list(out.iterdir()):raise ValueError('output directory must be empty; existing records are never overwritten')
    checks=load('drawing-checklist-v1.json');hw=load('hardware-catalog-v1.json');trials=load('bend-trials-v1.json');checks.update(project_id=project_id,release=code)
    for name,data in [('CHECKLIST',checks),('HARDWARE',hw),('BEND_TRIALS',trials)]:
        data['release']=code;(out/f'{code}_{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    review_headers=['ID','阶段','检查要求','应有证据','结果','本单证据/文件及页码','检查人','检查日期','不适用理由']
    review_rows=[[r[k]for k in ['id','group','requirement','evidence_needed','result','evidence','reviewer','reviewed_at','na_reason']]for r in checks['items']]
    hw_headers=['ID','类别','螺纹','安装孔mm','孔公差mm','最小板厚mm','HRB上限','孔心最小边距mm','厂家/型号','来源状态','长度mm','备注']
    kind_cn={'tap_pilot':'攻丝底孔','clearance':'螺钉过孔','handle_pattern':'把手孔型','clinch_nut':'压铆螺母','blind_standoff':'盲孔螺母柱','clinch_stud':'压铆螺钉','standoff':'螺母柱','weld_nut':'焊接螺母'}
    state_cn={'project_confirmed':'特定项目已确认','shop_reference':'车间用途参考','mounting_pattern':'安装孔型参考','guide_candidate':'指导书候选','unresolved_variant':'变体未定','catalog_reference':'厂家目录参考','pending_selection':'待选型'}
    hw_rows=[[r['id'],kind_cn[r['kind']],r['thread'],r['hole_mm'],('+'+str(r['hole_plus_mm'])+' / -'+str(r['hole_minus_mm']))if r['hole_plus_mm']is not None else'未核',r['min_sheet_mm'],r['max_hrb'],r['center_edge_min_mm'],(r['manufacturer']or'')+' '+(r['model']or'未选具体型号'),state_cn[r['status']],r['length_mm'],r['notes']]for r in hw['items']]
    trial_headers=['样本ID','同条件组ID','材质/批次','名义厚mm','实测厚mm','设备ID','上模ID','下模ID','下模V mm','实测内角°','实测内R mm','平坯长L0 mm','外包A mm','外包B mm','BD mm(计算)','BA mm(计算)','K(计算)','目标A mm','目标B mm','目标内角°','边长允许偏差mm','角度允许偏差°','测量证据','审核人','状态']
    write_csv(out/f'{code}_CHECKLIST.csv',review_headers,review_rows);write_csv(out/f'{code}_HARDWARE.csv',hw_headers,hw_rows);write_csv(out/f'{code}_BEND_TRIALS.csv',trial_headers,[])
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.formatting.rule import CellIsRule
    from openpyxl.workbook.properties import CalcProperties
    wb=Workbook();intro=wb.active;intro.title='使用说明'
    notes=[['工艺工作记录工具',code],['适用方式','助手接单后为本单建立副本并填写已有来源，不把空白模板当已验收结果。'],['出图检查','32项；通过填证据/检查人/日期，不适用写理由；JSON可由命令校验。'],['五金参数','13条；来源与型号独立保存。未知孔径/柱长/板厚留空；厂家参考不等于工厂压装合格。'],['重要差异','指导书M4压铆螺母组5.4，与PEM具体型号5.41(+0.08/0)并列，不互相覆盖。'],['试折记录','当前没有工厂实测数据。只接受单刀试件；A/B为外包自由边到虚拟尖角尺寸。'],['计算','弯转角=180-实测内角；BD=A+B-L0；BA=2(R+t)tan(弯转角/2)-BD；K=(BA/弯转角弧度-R)/t。'],['再利用条件','材质/批次/厚度/设备/上模/下模/V/角度/工艺一致；至少3个独立样本，审核后才可转标定表。'],['手工操作尺寸','成形尺寸、展开心距和后挡料分别记录，不由K值推断机台设定。'],['工作边界','不自动修改已有CAD、孔径或生成管线参数；网页资料数值不能直接替代本单确认。'],['记录校验','python scripts/workshop_records.py check-review 本单_CHECKLIST.json'],['试折统计','python scripts/workshop_records.py calibrate 本单_BEND_TRIALS.json'],['归档','本工具是管理资料；具体订单仍按客户图纸/YYYYMMDD/订单号/VER归档。']]
    for row in notes:intro.append(row)
    def sheet(name,headers,rows,widths):
        ws=wb.create_sheet(name);ws.append(headers)
        for row in rows:ws.append(row)
        ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
        for i,width in enumerate(widths,1):ws.column_dimensions[__import__('openpyxl').utils.get_column_letter(i)].width=width
        return ws
    review=sheet('出图检查',review_headers,review_rows,[12,13,46,43,12,30,12,18,25]);dv=DataValidation(type='list',formula1='"未检查,通过,不通过,不适用"');dv.errorTitle='请选择检查结果';dv.error='只允许四种结果';dv.showErrorMessage=True;dv.errorStyle='stop';review.add_data_validation(dv);dv.add('E2:E33')
    hardware=sheet('五金参数',hw_headers,hw_rows,[25,18,11,12,16,14,12,16,24,22,12,65])
    trial=sheet('试折实测',trial_headers,[[None]*24+['待测量']for _ in range(30)],[18,18,24,12,12,16,16,16,12,14,14,16,14,14,15,15,15,14,14,14,16,16,35,16,16])
    for row in range(2,32):
        valid=f'AND(COUNT(E{row},J{row}:N{row})=6,E{row}>0,J{row}>0,J{row}<180,K{row}>=0,MIN(L{row}:N{row})>0)'
        trial[f'O{row}']=f'=IF({valid},M{row}+N{row}-L{row},"")'
        trial[f'P{row}']=f'=IF({valid},2*(K{row}+E{row})*TAN(RADIANS(180-J{row})/2)-O{row},"")'
        trial[f'Q{row}']=f'=IF({valid},(P{row}/RADIANS(180-J{row})-K{row})/E{row},"")'
        for col in ['O','P','Q']:trial[f'{col}{row}'].number_format='0.000000';trial[f'{col}{row}'].fill=PatternFill('solid',fgColor='E9F1FB')
    trial.conditional_formatting.add('Q2:Q31',CellIsRule(operator='lessThan',formula=['0'],fill=PatternFill('solid',fgColor='FFC7CE')));trial.conditional_formatting.add('Q2:Q31',CellIsRule(operator='greaterThan',formula=['1'],fill=PatternFill('solid',fgColor='FFC7CE')))
    sv=DataValidation(type='list',formula1='"待测量,待审核,已审核,拒绝"');sv.showErrorMessage=True;sv.errorStyle='stop';trial.add_data_validation(sv);sv.add('Y2:Y31')
    sources=sheet('来源索引',['记录ID','来源','核对日期','适用范围'],[[r['id'],r['source'],r['verified_on'],r['scope']or r['notes']]for r in hw['items']],[28,95,18,80])
    for row in sources.iter_rows(min_row=2):
        if str(row[1].value).startswith('https://'):row[1].hyperlink=row[1].value;row[1].style='Hyperlink'
    intro.column_dimensions['A'].width=22;intro.column_dimensions['B'].width=125
    for ws in wb:
        for cell in ws[1]:cell.font=Font(name='微软雅黑',size=11,bold=True,color='FFFFFF');cell.fill=PatternFill('solid',fgColor='173B62')
        ws.row_dimensions[1].height=30
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                if not cell.font.bold:cell.font=Font(name='微软雅黑',size=11)
                cell.alignment=Alignment(vertical='top',wrap_text=True)
            ws.row_dimensions[row[0].row].height=68 if ws.title in ['出图检查','五金参数','来源索引']else 42
        ws.page_setup.orientation='landscape';ws.page_setup.paperSize=ws.PAPERSIZE_A3;ws.print_title_rows='1:1';ws.page_setup.scale=100;ws.sheet_properties.pageSetUpPr.fitToPage=False
    wb.calculation=CalcProperties(calcId=191029,fullCalcOnLoad=True);wb.save(out/f'{code}_WORKSHOP_RECORDS.xlsx')
    # Self-contained readable preview; narrow print tables complement the editable workbook.
    esc=lambda x:html.escape('待确认'if x is None else str(x))
    def table(headers,rows):return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+esc(x)+'</th>'for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(x)+'</td>'for x in row)+'</tr>'for row in rows)+'</tbody></table></div>'
    htmltext='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>出图检查、五金参数与试折记录</title><style>body{font-family:system-ui,"Microsoft Yahei",sans-serif;max-width:1200px;margin:28px auto;padding:0 20px;color:#172b40;line-height:1.65}h1{font-size:25px}h2{margin-top:32px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{border:1px solid #bdcbd8;padding:8px;vertical-align:top;text-align:left}th{background:#eef4fa}.scroll{overflow:auto}button{padding:9px 20px}small{color:#53677c}@media print{button{display:none}body{max-width:none;margin:0;font-size:11pt}h2{break-before:page}h2:first-of-type{break-before:auto}thead{display:table-header-group}tr{break-inside:avoid}.scroll{overflow:visible}table{font-size:10pt}@page{size:A3 landscape;margin:12mm}}</style><h1>出图检查、五金参数与试折记录</h1>'''
    htmltext+='<small>'+esc(code)+' · 2026-12-29 · 工作资料</small><p><button onclick="window.print()">打印 / 保存PDF</button></p><p>以后由出图助手为每单建立记录，已有资料直接核对；缺少实测数据时留空并标明影响范围。</p><h2>一、统一出图检查：32项</h2>'+table(review_headers[:4],[r[:4]for r in review_rows])
    htmltext+='<h2>二、五金参数：13条来源记录</h2><p>型号、安装孔、板厚、材质硬度和边距共同核对。指导书5.4与厂家5.41分别保留；未知柱长不猜。</p>'+table(['名称/型号','用途/螺纹','安装孔mm','孔公差','最小板厚','HRB上限','孔心边距','来源状态'],[[hw['items'][i]['name'],r[1]+' / '+r[2],r[3],r[4],r[5],r[6],r[7],r[9]]for i,r in enumerate(hw_rows)])
    htmltext+='<h2>三、试折补偿记录：实测库目前为空</h2><p>A/B均量到外表面虚拟尖角；单刀试件，弯转角=180−实测内角。</p><p>BD=A+B−L0；BA=2(R+t)tan(弯转角/2)−BD；K=(BA/弯转角弧度−R)/t。</p><p>同材质/批次/厚度、设备、上模、下模、V槽、目标角度与工艺至少3个独立样本；统计值仍须审核，不能自动成为工厂标定值。</p>'+table(['样本ID','实测t','实测内R','内角','平坯L0','外包A','外包B','证据'],[['','','','','','','','']for _ in range(5)])
    htmltext+='<h2>四、来源</h2><ul>'+''.join('<li>'+esc(r['id'])+'：'+('<a href="'+esc(r['source'])+'">厂家资料</a>'if r['source'].startswith('https://')else esc(r['source']))+'</li>'for r in hw['items'])+'</ul><p>这是记录与查阅工具，不自动改图，不替代首件制造验收。</p></html>'
    (out/f'{code}_PREVIEW.html').write_text(htmltext)
    (out/f'{code}_README.txt').write_text(code+'\nWORKSHOP_RECORDS.xlsx：可编辑工作簿（使用说明、出图检查、五金参数、试折实测、来源索引）。\nPREVIEW.html：直接打开查看，也可打印或保存PDF。\nCSV/JSON：同版可编辑记录与机读数据，五金未知值留空；当前无工厂实测试折数据。\n这是管理资料包，不是客户工程图或生产放行；导出时不读取/修改客户图纸。\n')
    return {'output':str(out.resolve()),'check_items':len(checks['items']),'hardware_entries':len(hw['items']),'actual_bend_records':len(trials['records'])}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='action',required=True)
    e=sub.add_parser('export');e.add_argument('--out',required=True);e.add_argument('--code',required=True);e.add_argument('--project-id',default='')
    for name in ['check-review','calibrate']:
        c=sub.add_parser(name);c.add_argument('input')
    a=p.parse_args()
    try:
        if a.action=='export':r=export(a.out,a.code,a.project_id)
        elif a.action=='check-review':r=validate_review(json.loads(Path(a.input).read_text()))
        else:r={'groups':calibrate(json.loads(Path(a.input).read_text())['records']),'manufacturing_approved':False}
        print(json.dumps(r,ensure_ascii=False,indent=2));return 0 if a.action!='check-review'or r['record_complete']else 2
    except (ValueError,KeyError,TypeError)as error:print(json.dumps({'error':str(error)},ensure_ascii=False));return 2
if __name__=='__main__':raise SystemExit(main())
