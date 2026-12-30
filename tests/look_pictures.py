"""Only the sample pictures of the looks, no filming."""
s=open('tests/make_looks.py').read();s=s[:s.index('try: f.shoot()')]
exec(compile(s,'tests/make_looks.py','exec'))
for i,k in enumerate(L): f.still(i); Image.open(f.img(i)).convert("RGB").save(f"{out}/look_{k}.jpg",quality=93); os.remove(f.img(i)); print(k,flush=True)
