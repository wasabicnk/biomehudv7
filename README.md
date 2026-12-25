# Biome HUD (client-side) - Fabric 26.3

Repo layout: skin.png (your skin, 64x64), tools/gen_art.py (generates the biome pixel-art at build time),
src/main/java/com/example/biomehud/BiomeHud.java, src/main/resources/fabric.mod.json, gradle files, .github/workflows/build.yml

Build: push to GitHub -> Actions -> artifact "biomehud-jar".  Local: python tools/gen_art.py src/main/resources/assets/biomehud/textures/gui skin.png ;
copy skin.png to src/main/resources/assets/biomehud/textures/gui/skin.png ; gradle build

In game: /biomehud (settings menu), /biomehud toggle

v6: the character is now baked at build time from skin.png by tools/chibi_render.py (a tiny ray-caster that draws the
'Minecraft Live' chibi: big head, squashed body, per-part outlines). tools/gen_chibi.py writes the sprite atlas
chibi.png / chibi_flip.png (one row per clip). Clips: idle (breathing + blink), walk, sprint, sneak, cheer (16-frame jump on biome change), sit (legs stretched),
read, doze, hum, dance, stretch, look, wave, shake, spin. Row order in gen_chibi.py ORDER must match enum Clip in BiomeHud.java.
Needs: pip install pillow numpy
