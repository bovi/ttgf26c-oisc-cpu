"""Reduce both single-clock machines to their exact one-step Boolean functions."""
import json
from pathlib import Path
TOP='tt_um_bovi_flipjump'
def load(kind):
    j=json.load(open(kind+'.json'))
    m=j['modules'][TOP]
    names={}; aliases={}
    for name,v in m['netnames'].items():
        if v['hide_name']: continue
        for i,b in enumerate(v['bits']):
            n=name if len(v['bits'])==1 else f'{name}[{i}]'
            names[n]=b
            aliases.setdefault(b,set()).add(n)
    ffs={k:c for k,c in m['cells'].items() if c['type']=='$_DFF_P_'}
    clk=m['ports']['clk']['bits']
    assert {tuple(c['connections']['C']) for c in ffs.values()}=={tuple(clk)}
    assert not {c['type'] for k,c in m['cells'].items() if k not in ffs}-{ '$scopeinfo','$_NOT_','$_AND_','$_OR_','$_MUX_','$_XOR_'}
    q=[];d=[]
    for k,c in ffs.items():
        q.extend(c['connections']['Q'])
        d.extend(c['connections']['D'])
        del m['cells'][k]
    assert len(q)==len(set(q))
    for name,direction,bits in [('curr','input',q),('next','output',d)]:
        m['ports'][name]={'direction':direction,'bits':bits}
        m['netnames'][name]={'hide_name':0,'bits':bits,'attributes':{}}
    j['modules']={kind:m}
    Path(kind+'-comb.json').write_text(json.dumps(j))
    return names,aliases,q
on,oa,oq=load('orig');gn,ga,gq=load('gate')
def osv(w,name):
    bits=[oq.index(on[f'{name}[{i}]']) for i in reversed(range(2 if name=='ram.state' else 4))]
    return '{'+','.join('orig_'+w+f'[{b}]' for b in bits)+'}'
cpu=[0,8,4,12,2,10,6,1,9,5,13,3,11,7]
spi=[0,2,1]
assert on['state[0]'] in oq and on['ram.state[0]'] in oq
mapped={}
for i,b in enumerate(gq):
    special=None
    for name,encoding in [('state',cpu),('ram.state',spi)]:
        for j,state in enumerate(encoding):
            if b==gn.get(f'{name}[{j}]') or (name=='state' and state==1 and b==gn['ready']):
                special=name,state
    if special:
        mapped[i]=special
    else:
        partners=[j for j,ob in enumerate(oq) if (oa[ob]&ga[b])]
        assert len(partners)==1,(i,ga[b],partners)
        j=partners[0]
        mapped[i]=sorted(oa[oq[j]]&ga[b])[0]

regs=mapped
out=Path('reachable.v').open('w')
def put(s):print(s,file=out)
put(f'module step(input clk, ena, rst_n, input [7:0] ui_in, uio_in, input [{len(oq)-1}:0] orig_curr, input [{len(gq)-1}:0] gate_curr, output [{len(oq)-1}:0] orig_next, output [{len(gq)-1}:0] gate_next, output [7:0] gate_spi_probe, output related, next_related, ok);')
for k in ('orig','gate'):
    for name in ('uo_out','uio_out','uio_oe'):put(f'wire [7:0] {k}_{name};')
    put(f'{k} {k}_i (.rst_n(rst_n),.ena(ena),.clk(clk),.ui_in(ui_in),.uio_in(uio_in),.uo_out({k}_uo_out),.uio_out({k}_uio_out),.uio_oe({k}_uio_oe),.curr({k}_curr),.next({k}_next));')
for t in ('curr','next'):
    states=osv(t,'state'); spi=osv(t,'ram.state')
    put(f'wire [3:0] cpu_{t}={states}; wire [1:0] spi_{t}={spi};')
    ctrl=lambda name: f'orig_{t}['+str(oq.index(on[name]))+']'
    cpu=f'cpu_{t}'
    vals=[f'{cpu}<14',f'(spi_{t}<3 && (spi_{t}==1 || !'+ctrl('ram.sck')+'))']
    for i,b in enumerate(gq):
        name=regs[i]
        if isinstance(name,tuple):
            k,n=name
            req=f"({cpu if k=='state' else 'spi_'+t}=={n})"
            vals.append(f'(gate_{t}[{i}]=={req})')
            continue
        tag=name.split('[')[0]
        conds=[]
        if tag=='operand':
            conds=[f'{cpu}==5',f'{cpu}==6',f'{cpu}==7']
            if int(name.split('[')[1].split(']')[0])<8:conds.append(f'{cpu}==4')
        elif tag=='flip_addr':
            conds=[f'{cpu}=={n}' for n in (8,9,10,11)]+[ctrl('reading_jump')]
        elif tag=='ram.write_data':
            conds=[f'{cpu}=={n}' for n in (6,9,11,13)]
        elif tag=='shifts':
            conds=[f'{cpu}==6']
        elif tag=='ram.sampled_miso':
            conds=[f'(spi_{t}==1 && '+ctrl('ram.sck')+')']
        comparison=f'(gate_{t}[{i}]=={ctrl(name)})'
        if conds:comparison='(!('+' || '.join(conds)+') || '+comparison+')'
        vals.append(comparison)
    put('assign '+('related' if t=='curr' else 'next_related')+' = '+' && '.join('('+v+')' for v in vals)+';')
put('assign gate_spi_probe=gate_uio_out;')
put('assign ok= !related || (next_related && gate_uo_out==orig_uo_out && gate_uio_out==orig_uio_out && gate_uio_oe==orig_uio_oe); endmodule;'.replace('endmodule;','endmodule'))
put(f'module base(input clk,ena,rst_n,input [7:0] ui_in,uio_in,output related, output [7:0] gate_spi_probe); reg [{len(oq)-1}:0] orig_curr; reg [{len(gq)-1}:0] gate_curr; wire [{len(oq)-1}:0] orig_next; wire [{len(gq)-1}:0] gate_next;')
put('step dut(.clk(clk),.ena(ena),.rst_n(rst_n),.ui_in(ui_in),.uio_in(uio_in),.orig_curr(orig_curr),.gate_curr(gate_curr),.orig_next(orig_next),.gate_next(gate_next),.gate_spi_probe(gate_spi_probe),.related(related));always @(posedge clk) begin orig_curr<=orig_next; gate_curr<=gate_next; end endmodule')
