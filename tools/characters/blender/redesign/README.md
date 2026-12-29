# Tio figurer i Blender

Bygger `authoring/characters/redesign/Hearthside-Characters.blend` från spelets egna kroppar (`authoring/characters/bodies/ubc_*/fitting.blend`)
och mått tagna på referensbilderna. Skriver inget till `public/`: spelet använder fortfarande de tidigare modellerna.
Blend-filerna i `authoring/characters/redesign/` ligger inte i repot (120 och 170 MB, GitHub tar högst 100 MB per fil). Klädfilen byggs från originalet med `outfits.py`; spara originalet på annat håll.

1. Gör `ubc_female_keyed.blend` och `ubc_male_keyed.blend` med `stage_morph.py --save-as` (formnycklarna young, build2 och weight).
2. `blender -b --factory-startup --python make_scene.py -- --src <mapp med keyed-filerna> --repo <repo> --out <fil.blend> --refs <referensbilder> [--shots <mapp>] [--tex 2048]`

Utan `--refs` byggs bebis, barn och tonåring utan likhetssteget och med den enklare hudfärgen. Bygget tar omkring tio minuter och behöver 4 GB minne; kör bara ett åt gången.

Blender behöver numpy. Saknas det i systemets Python: lägg det i en egen mapp och kör med `PYTHONPATH=<mapp> blender --python-use-system-env …`.

| Fil | Innehåll |
| --- | --- |
| `figures.py` | mått per figur: ansikte, benskalor, omfång |
| `proportions.py` | barn och bebisar: benlängder, pose och bredd uträknade från ledpunkter i referensbilden |
| `likeness.py` | bebis, barn och tonåring dras mot referensbilden: kontur, hår och målad färg. Kräver `--refs` (`female.png`, `male.png`) |
| `geometry.py` | ansiktsform, kroppsomfång, pose, tillskärning av plagg |
| `surface.py` | hud: bakade plan och målad färg, ögonbryn |
| `hair.py` | frisyrer |
| `clothes.py`, `build.py` | plagg, klädbyte, studio |
| `make_scene.py` | hela bygget med kontroller |
| `tailor.py` | skrädderi: tyg runt den poserade kroppen, detaljer, målad textur, vikter |
| `outfits.py` | de tio nya plaggen, ett mönster per figur |
| `ansikte.py` | tar bort målade skuggor i de unga ansiktena (mellan näsa och mun, och längs käken på `F_child` och `F_teen`); bara hudbilden i klädfilen ändras |
| `profil.py` | näsan och öronen sedda från sidan, på alla tio i klädfilen: rundare nästipp som inte hänger, modellerade öron i stället för platta. De 626 nya öronpunkterna per figur har `SpelVertex` = −1 (finns inte i spelets eget nät) |
| `underlag.py` | basdräkten för barn och tonåring i två delar, med korta delar för tonåring; hudbitar där basdräkten satt, och utjämnad hud längs dess gamla kanter (`calm`, `unfold`) |
| `bad.py` | badkläder för barn och tonåring, som ersätter basdräkten |

Kläder byts med egenskaperna `Topp`, `Nederdel` och `Underplagg` på varje rigg. Bebis, barn och tonåring är alltid klädda:
huden under bröst och höfter finns inte i filen. Undantaget är `M_teen`, som i klädfilen har hud på överkroppen till badshortsen.

## Nya plagg

`outfits.py` syr ett plagg per figur efter klädkatalogerna (fler delar till samma klädsel står i `EXTRA`) och sparar en ny fil. Originalet ändras inte. Bygget tar omkring åtta minuter med renderingar.

`blender -b authoring/characters/redesign/Hearthside-Characters.blend --python tools/characters/blender/redesign/outfits.py -- --out authoring/characters/redesign/Hearthside-Characters-Klader.blend [--only F_teen,M_teen] [--shots <mapp>]`

Egenskapen `Plagg` på varje rigg: 1 visar det nya plagget, 2 och 3 badkläder (barn och tonåring, se nedan), 0 ger tillbaka `Topp`, `Nederdel` och `Underplagg`. Med `--only` innehåller den sparade filen bara de valda figurernas nya plagg.

| Ålder | F | M |
| --- | --- | --- |
| bebis | F42 molnsovdräkt | M42 månsovdräkt |
| barn | F90 järneksklänning | M90 astronautdräkt |
| tonåring | F85 stjärnklänning | M81 skatehoodie och M82 jeans |
| vuxen | F70 jumpsuit | M39 mekanikeroverall |
| äldre | F80 sammetsklänning | M80 morgonrock |

### Underlag för barn och tonåring

Under de nya plaggen är basdräkten delad i topp (`Linne`) och shorts (`Innershorts`). Tonåringarna har också `Kort_topp`, som lämnar magen fri, och `Korta_shorts`,
som slutar omkring 6 cm nedanför grenen i stället för 15. De väljs med `Undertopp` och `Undershorts` på riggen (0 lång, 1 kort) och gäller när `Plagg` är 1. Förval per plagg står i `UNDER` i `outfits.py`.
När `Plagg` är 1 visas alltid en topp och ett par shorts: under bröst och höfter finns ingen hud i filen. `Larhud` är låren mellan filens hudkant och shortsen.
Bygget stannar om någon kombination lämnar ett hål.

### Badkläder för barn och tonåring

Badkläderna bärs i stället för basdräkten, inte ovanpå den. Med `Plagg` på 2 eller 3 döljs basdräkten, vardagsplagget och `Topp`/`Nederdel`.

| Figur | `Plagg` 2 | `Plagg` 3 |
| --- | --- | --- |
| `F_child` | `Baddrakt` | |
| `F_teen` | `Baddrakt` | `Badtopp` och `Badunderdel` |
| `M_child` | `Badtroja` och `Badshorts` | |
| `M_teen` | `Badshorts`, bar överkropp | |

`Badhud`, `Badhud_2` och `Overkropp` är huden som syns bredvid badkläderna, med egna små bilder: färgen från huden runt om och kroppens egna plan ur `_plan`, så att den ser ut som resten.
Tonåringarna har målad navel som de vuxna (`NAVEL` i `underlag.py`). Under själva badkläderna finns ingen hud, och shortsen har foder i samma färg.
Bygget stannar (`COVER`, `STOP`) om badkläder och hud lämnar ett hål. `CHECK`-raderna gäller inte badkläderna, eftersom de mäts med `Plagg` = 1.
