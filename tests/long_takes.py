"""Can one 12-second order hold several shots? Fewer orders mean less waiting in the free queue."""
import re,sys;s=open('tests/make_looks.py').read()
s=re.sub(r'L = \{.*?\n\}\n','''L = {
 "cartoon3d": ("Wide shot of a cosy brick bakery at dawn. A tired round baker with a grey moustache and a white apron opens the iron door of a big oven, warm light on his face", "SHOTS"),
 "real": ("A young woman with curly dark hair and a mustard raincoat runs down a rainy cobbled street holding a small paper boat", "She runs toward the camera, kneels at the gutter, sets the paper boat on the rushing water, then the camera follows the boat as it races away along the street, spinning past wet leaves and out into the light"),
}
''',s,flags=re.S)
s=s.replace('"seconds": 5, "style"','"seconds": 12, "style"').replace('i * 5.0','i * 12.0').replace('5.0 * len(L)','12.0 * len(L)')
s=s.replace('j = make.Job("looks"','''cp2 = script.clip_prompt
def multi(s, x, o, st):
    if x["move"] != "SHOTS": return cp2(s, x, o, st)
    return "3D animated family film. Three shots with clean cuts between them. Shot 1, 0 to 4 seconds, wide: the baker opens the oven door and leans in, warm light flickers on his face. Cut to shot 2, 4 to 8 seconds, close-up inside the oven: a tiny green baby dragon sleeps curled around a loaf of bread, breathes out a small puff of smoke and opens one eye. Cut to shot 3, 8 to 12 seconds, medium: the baker jumps back in surprise and drops his hat, then smiles as the little dragon climbs onto his shoulder. Same baker, clothes and bakery in every shot. Natural sound only, nobody speaks, no music. No text."
script.clip_prompt = multi
j = make.Job("looks"''')
exec(compile(s,'tests/make_looks.py','exec'))
