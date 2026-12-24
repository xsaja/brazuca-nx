"""The soft shadow's four gathers against its sixteen lookups (tools/deko3d_glsl_opt.py, pass pcfgather; wc14_shadow_gather).

  py -E tools/tests/shadow_gather_test.py [--sizes]

For each game shader with the lookups: that the original reads only .x of each; that its fetch constants are the ones the
renderer lists; and, with the very text the pass writes, that both ways read the same texel at 268 million places on this
PC's NVIDIA GPU (Vulkan SDK, clang). --sizes: also what the console's compiler makes of each (with the constant off, the
same code as without the pass).
"""
import concurrent.futures as cf, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import deko3d_glsl_opt as opt
SHADERS, OUT = os.path.join(ROOT, 'out/deko3d_shaders'), os.path.join(ROOT, 'out/t/gather')
SDK = os.environ.get('VULKAN_SDK', 'C:/VulkanSDK/1.4.363.0')
os.makedirs(OUT, exist_ok=True)
bad, blocks, old, new = 0, {}, {}, {}
listed = {h: int(m, 16) for h, m in re.findall(r'\{0x([0-9A-F]{16})ull, 0x([0-9A-F]+)u\}', open(
    os.path.join(ROOT, 'app/src/renut_engine/gpu/render/wc14_shadow_gather.cpp'), encoding='utf-8').read())}
for name in sorted(os.listdir(os.path.join(SHADERS, 'glsl_opt'))):
    if not name.startswith('ps_'):
        continue
    text = open(os.path.join(SHADERS, 'glsl_opt', name), encoding='utf-8').read()
    done = opt.pass_pcfgather(text) if 'g_wc14Gather' not in text else text
    if done == text and 'g_wc14Gather' not in text:
        continue
    h = name[3:19]
    old[h], new[h] = text, done
    hlsl = open(os.path.join(SHADERS, 'early_alpha_hlsl', f'ps_{h.lower()}.hlsl'), encoding='utf-8').read()
    lookups = re.findall(r'= tfetch2D\((\w+), \w+, [^;]*float2\(-?[01]\.5, -?[01]\.5\)\)(\.\w+);', hlsl)
    heads = [m.start() for m in re.finditer(r'vec2 dk_pcf_\d+i = ', done)]
    fetches = 0
    for at in heads:
        end = at
        for _ in range(16):
            end = done.index(') : texture(', end) + 4
        end = done.index(';\n', done.index('texture(', end))
        body = done[at:end + 1]
        fetches |= 1 << int(re.search(r'g_sasrtPlainFetch >> (\d+)u', done[end:]).group(1))
        size = re.search(r'i = vec2\(1\.0\) / (.*);\n', body).group(1)
        uv = re.search(r'textureGather\(\w+, (.*?) \+ \(vec2', body).group(1)
        tex = re.search(r'textureGather\((\w+)', body).group(1)
        lines = [l for l in body.split('\n') if 'dk_pcf' in l]
        assert len(lines) == 21, (name, len(lines))
        t = '\n'.join(lines).replace(size, 'SIZE').replace(uv, 'UV').replace(f'({tex},', '(T,')
        t = t.replace('dk_pcf' + re.search(r'vec2 dk_pcf(_\d+)i = ', t).group(1), 'dk_pcf')
        for i, v in enumerate(re.findall(r'vec4 (_\d+) = ', t)):
            t = re.sub(r'\b' + v + r'\b', f'tap{i}', t)
        t = re.sub(r' +', ' ', t)
        blocks.setdefault(t, []).append(h)
    if len(lookups) != 16 * len(heads) or any(c != '.x' for _, c in lookups) or listed.get(h) != fetches:
        bad += 1
        print('FAIL', h, len(lookups), len(heads), 'fetches %X, listed' % fetches, listed.get(h))
print(len(new), 'shaders,', len(listed), 'listed;', len(blocks), 'different texts of the lookups')
bad += set(new) != set(listed)
exe = os.path.join(OUT, 'shadow_gather_test.exe')
subprocess.run(['clang++', '-std=c++20', '-O1', '-w', f'-I{SDK}/Include', os.path.join(ROOT, 'tools/tests/shadow_gather_test.cpp'),
                f'-L{SDK}/Lib', '-lvulkan-1', '-o', exe], check=True)
for n, (t, who) in enumerate(blocks.items()):
    def pick(way):  # the block's sixteen values, one way
        names = re.findall(r'vec4 (\w+) = g_wc14Gather \? vec4', t)
        return '{ ' + t.replace('g_wc14Gather', way) + '\n' + ''.join(f'{way[0]}[{i}] = {v}.x; ' for i, v in enumerate(names)) + '}'
    comp = '''#version 460
layout(local_size_x=256) in; layout(binding=0) uniform sampler2D T; layout(binding=1) buffer R { uint bad, unused, run, first[13]; } r;
layout(push_constant) uniform P { uint seed, mode, w, h; float bias; } p;
uint s; uint rnd(){ s^=s<<13; s^=s>>17; s^=s<<5; return s*0x9E3779B1u; }
const bool gathers = true, lookups = false;
void main(){ s=(gl_GlobalInvocationID.x+1u)*0x85EBCA6Bu ^ p.seed; rnd(); rnd(); vec2 SIZE=vec2(p.w,p.h);
  for(int n=0;n<64;++n){ vec2 UV=vec2(rnd()>>8,rnd()>>8)/16777216.0;
    if(p.mode==1u) UV=(vec2(rnd()%p.w,rnd()%p.h)+vec2(rnd()&1u,rnd()&1u)*0.5+(UV-0.5)/64.0)/SIZE; else if(p.mode==2u) UV=UV*1.5-0.25;
    float g[16], l[16];
''' + pick('gathers') + '\n' + pick('lookups') + '''
    bool bad=false; for(int i=0;i<16;++i) if(g[i]!=l[i]) bad=true;
    atomicAdd(r.run,1u); if(bad && atomicAdd(r.bad,1u)==0u){ r.first[0]=floatBitsToUint(UV.x*SIZE.x); r.first[1]=floatBitsToUint(UV.y*SIZE.y); } } }
'''
    src, spv = os.path.join(OUT, f't{n}.comp'), os.path.join(OUT, f't{n}.spv')
    open(src, 'w', encoding='utf-8', newline='\n').write(comp)
    subprocess.run([f'{SDK}/Bin/glslc', '-O', '--target-env=vulkan1.1', src, '-o', spv], check=True)
    r = subprocess.run([exe, spv], capture_output=True, text=True)
    print(f'text {n}, {len(who)} times, {"differs too much" if r.returncode else "right"}:\n{r.stdout.rstrip()}', flush=True)
    bad += r.returncode != 0
if '--sizes' in sys.argv:
    import deko3d_shader_stats as st, deko3d_variant_cache as dvc
    st.TABLE = st.opcode_table()
    live = {901: 0xfff0, 903: 8, 926: 0xffffffff, 1378: 1, 1406: 1}
    jobs = []
    for h in new:
        for t, spec in ((old[h], live), (new[h], live), (new[h], {**live, 1411: 1})):
            jobs.append((0, 'frag', dvc.variant_text(t, dvc.variant_defines(dvc.spec_defaults(t), spec)).encode()))
    with cf.ThreadPoolExecutor(10) as ex:
        res = [r[1] for r in ex.map(st.compile_stats, jobs)]
    for i, h in enumerate(new):
        a, b, c = res[3 * i:3 * i + 3]
        bad += a != b or not c
        print(h, 'off: the same' if a == b else 'off: DIFFERS', '| lookups %d -> %d, instructions %d -> %d, registers %d -> %d' % (
            a['classes']['tex'], c['classes']['tex'], a['instr'], c['instr'], a['gprs'], c['gprs']))
print('FAIL' if bad else 'OK')
sys.exit(bool(bad))
