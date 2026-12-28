"""Limited topology checks. Never infer function from a user-supplied net name."""
from collections import Counter, defaultdict
import re

SOURCE='https://www.ti.com/lit/ds/symlink/lm5175.pdf#page=4'
CRITICAL={'VISNS','VOSNS','COMP','ISNSP','ISNSN','ISNS+','ISNS-','CSG','SLOPE'}
def norm(x):
    return re.sub(r'[()\s_]','',str(x).upper()).replace('−','-').replace('–','-')

def review(plan):
    """Evaluate project data afresh. Do not trust cached status fields."""
    nets=plan['targetNetlist']
    names=plan.get('pinNames') or {}
    counts=Counter(n for n in nets.values() if n)
    findings=[]; notes=[]; profiles=[]
    parts={p['ref']:p for p in plan['parts']}
    def net(r,p):
        return nets.get(r+'.'+str(p),'')
    edges=defaultdict(set)
    for r in parts:
        if not re.fullmatch(r'[RC]\d+',r,re.I):continue
        a,b=net(r,1),net(r,2)
        if a and b and a!=b:
            edges[r[0].upper(),a].add(b)
            edges[r[0].upper(),b].add(a)
    def via(part,a,b):
        return b in edges[part,a]
    def pair(a,b):
        return bool((edges['R',a]&edges['C',b]) or (edges['C',a]&edges['R',b]))
    def add(rule,p,msg,related=None):
        k=ref+'.'+str(p)
        findings.append(dict(code='ELEC_INCOMPLETE',rule=rule,pin=k,pinName=pn.get(str(p),''),
                             net=nets.get(k,''),message=msg,related=related or []))
    for ref,part in sorted(parts.items()):
        pn=(names.get(ref) or {})
        model=norm(part.get('value',''))
        if str(part.get('lcsc','')).upper()=='C15483' or model.startswith('TPS63020DSJ'):
            if str(part.get('lcsc','')).upper()=='C181517' or model.startswith('LM5175'):
                add('IDENTITY_CONFLICT',1,'立创料号与芯片型号冲突，请核对器件。')
            profiles.append(dict(ref=ref,profile='TPS63020-DSJ',source='https://www.ti.com/lit/ds/symlink/tps63020.pdf#page=13'))
            n=lambda k:net(ref,k)
            for pin,expected in enumerate('VINA GND FB VOUT VOUT L2 L2 L1 L1 VIN VIN EN PS/SYNC PG PGND'.split(),1):
                if norm(pn.get(str(pin),''))!=expected:add('PIN_MAP',pin,'核实 DSJ 引脚名与实际符号，预期 '+expected)
                if pin!=14 and (not n(pin) or counts[n(pin)]<2):add('MISSING_FUNCTION',pin,'功能脚缺少有效连接 '+expected)
            for a,b in [(4,5),(6,7),(8,9),(10,11)]:
                if n(a)!=n(b):add('PARALLEL_PINS',a,'同一功能的引脚必须成组核对。',[ref+'.'+str(b)])
            if len({n(k) for k in (2,3,4,6,8,10)})!=6:add('POWER_NET_SHORT',3,'输入、输出、开关端、反馈和控制地须区分。')
            if n(15) in {n(k) for k in (1,3,4,6,8,10)}:add('PGND_SHORT',15,'功率地不能短接电源或信号。')
            if not any(r.upper().startswith('L') and {net(r,1),net(r,2)}=={n(6),n(8)} for r in parts):
                add('INDUCTOR_PATH',6,'未识别到跨两个开关端的电感。')
            if not (via('R',n(3),n(4)) and via('R',n(3),n(2))):add('FB_PATH',3,'核对输出至 FB 至控制地的分压器。')
            for a,b in [(1,2),(10,15),(4,15)]:
                if not via('C',n(a),n(b)):add('DECOUPLING',a,'未识别直连去耦电容，检查采样点及回路。')
            if n(1)==n(10):
                notes.append(dict(rule='VINA_TIE_REVIEW',ref=ref,detail='旧例将 VINA 与 VIN 并网。TI Rev.I 图 7 已去掉外部直连，真实交接请按该图单独接旁路电容。'))
                if len([r for r in parts if r.startswith('C') and {net(r,1),net(r,2)}=={n(1),n(2)}])<2:
                    add('SHARED_INPUT_CAPS',1,'共网时不能仅用同一个电容充当输入储能和控制旁路。')
            elif n(1) in {n(k) for k in (2,3,4,6,8)}:add('VINA_SHORT',1,'核对 VINA 旁路。')
            continue
        known=str(part.get('lcsc','')).upper()=='C181517' or model.startswith('LM5175PWP')
        if not known:
            if model.startswith('LM5175'):
                add('PACKAGE_REVIEW',3,'LM5175 封装尚未匹配 PWP 规则，按实际封装核对脚序。')
            if ref.upper().startswith('U'):
                for pin,label in sorted(pn.items()):
                    n=net(ref,pin)
                    if norm(label) in CRITICAL and n and counts[n]==1:
                        add('FUNCTION_SINGLETON',pin,'功能脚仅有一个端点。核对数据手册、外围和跨页连接。')
            continue
        profiles.append(dict(ref=ref,profile='LM5175-PWP',source=SOURCE))
        def n(p):return net(ref,p)
        for p,label in [(2,'VIN'),(3,'VISNS'),(9,'COMP'),(12,'VOSNS'),(13,'ISNS-'),(14,'ISNS+'),(15,'CSG'),(16,'CS')]:
            if norm(pn.get(str(p),''))!=label:
                add('PIN_MAP',p,'缺少预期脚名或封装脚序不匹配，预期 '+label)
        required={1:'EN/UVLO',2:'VIN',3:'VISNS',4:'MODE',5:'DITH',6:'RT/SYNC',7:'SLOPE',8:'SS',
                  9:'COMP',10:'AGND',11:'FB',12:'VOSNS',13:'ISNS(-)',14:'ISNS(+)',15:'CSG',16:'CS',
                  18:'SW2',19:'HDRV2',20:'BOOT2',21:'LDRV2',22:'PGND',23:'VCC',25:'LDRV1',
                  26:'BOOT1',27:'HDRV1',28:'SW1',29:'EP'}
        live=set()
        for p,label in required.items():
            if not n(p):
                add('REQUIRED_NC',p,label+' 未连接。核对该引脚的配置和允许的禁用方式。')
            elif counts[n(p)]==1:
                add('FUNCTION_SINGLETON',p,label+' 只有一个端点，缺少实际连接。')
            else:live.add(p)
        if {3,12}<=live and n(3)==n(12):
            add('SENSE_COLLISION',3,'输入检测 VISNS 与输出检测 VOSNS 同网，核对输入和输出电容取样点。',[ref+'.12'])
        elif {2,3}<=live and n(3)!=n(2):
            add('INPUT_SENSE_REVIEW',3,'VISNS 与 VIN 不同网，请复核输入电容取样点及滤波路径。',[ref+'.2'])
        for pin,ret in [(3,22),(12,22),(7,10),(8,10),(23,22),(20,18),(26,28)]:
            if {pin,ret}<=live and not via('C',n(pin),n(ret)):
                if ret==22 and via('C',n(pin),n(10)):continue
                add('CAP_PATH_REVIEW',pin,'未识别到直连电容，核对电容及回路。',[ref+'.'+str(ret)])
        if {9,10}<=live and not pair(n(9),n(10)):
            add('COMP_RC_REVIEW',9,'未识别 COMP 至 AGND 的串联 RC 支路，复核补偿拓扑与计算。')
        if {4,10,23}<=live and n(4) not in (n(10),n(23)) and not via('R',n(4),n(10)):
            add('MODE_REVIEW',4,'复核 MODE 电平或下拉电阻。')
        if {5,10}<=live and n(5)!=n(10) and not via('C',n(5),n(10)):
            add('DITH_REVIEW',5,'核对抖频配置与外部同步方式。')
        if {6,10}<=live and not via('R',n(6),n(10)):
            add('RT_REVIEW',6,'未识别 RT 电阻，请核对振荡器或外部同步电路。')
        if {11,10,12}<=live and not (via('R',n(11),n(12)) and via('R',n(11),n(10))):
            add('FB_REVIEW',11,'未识别从输出到 AGND 的反馈分压器。')
        if {13,14}<=live:
            if n(13)==n(14):
                notes.append(dict(ref=ref,rule='ISNS_DISABLED',net=n(13),message='ISNS± 同网，可选恒流功能禁用。另查 CS/CSG。'))
            elif not via('R',n(13),n(14)):
                add('ISNS_PATH_REVIEW',13,'未找到 ISNS± 之间的采样电阻，请复核检测路径。',[ref+'.14'])
        if {15,16}<=live:
            if n(15)==n(16):
                add('PWM_SENSE_SHORT',16,'PWM 电流检测 CS 与 CSG 同网，无法取得采样压差。',[ref+'.15'])
            elif not via('R',n(15),n(16)):
                add('PWM_SENSE_REVIEW',16,'未识别 CS/CSG 直接采样电阻，复核滤波路径和采样拓扑。',[ref+'.15'])
        # Only inspect a directly driven MOSFET with explicit D/G/S labels.
        for drive,sw,terminal in [(27,28,'S'),(25,28,'D'),(19,18,'S'),(21,18,'D')]:
            if not {drive,sw}<=live:continue
            for q in parts:
                if not q.upper().startswith('Q'):continue
                t={norm(label):net(q,p) for p,label in (names.get(q) or {}).items()}
                if t.get('G')!=n(drive) or not {'D','S'}<=set(t):continue
                if t[terminal]!=n(sw) and n(sw) in (t['D'],t['S']):
                    add('BRIDGE_DS_REVIEW',drive,q+' 的 D/S 方向与典型四开关桥不符，核对体二极管方向。',[q,ref+'.'+str(sw)])
    ids=['ELEC_INCOMPLETE:'+x['pin']+':'+x['rule'] for x in findings]
    return dict(status='BLOCKED' if ids else ('NO_FINDINGS' if profiles else 'NO_PROFILE'),
                profiles=profiles,findings=findings,blockedIds=ids,notes=notes,
                scope='Partial topology checks only. Values, stability and safety not verified.')
