#!/usr/bin/env python3
"""
Bring the locked story drafts into the site.

Reads each story's final .docx from the MRI book's Stories folder and rewrites
that story's entry in stories-data.js: title, authors, the opening paragraph as
the lead, the body (paragraphs, the drafts' bold subheadings, figures, notes)
and the numbered reference list. The topic, label and tags already on the
entry are kept, and so are its link's name and share line (slug, share). Citations stay exactly as the authors numbered them; the
Unicode superscript digits some drafts use become <sup> like the rest.

The photographs are cropped where the layout needs it, resized for the reader
and saved into images/ without their camera metadata (GPS included).

    python3 tools/import-stories.py              # all stories below
    python3 tools/import-stories.py 5 21         # just these

The numbers here are the stories' own (`num` in stories-data.js). The folders
and the Word files carry the stop's number on the journey instead (since
2 Dec 2026), so each folder is found by its name, never by its number.

Re-running overwrites the generated entries, so edit the drafts or the
STORIES table here rather than the entries in stories-data.js.
"""
import html
import importlib.util
import io
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image, ImageCms, ImageOps

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'stories-data.js'
IMAGES = ROOT / 'images'
BOOK = Path(os.path.expanduser('~/Desktop/Chambas/2026_07_MRI_Book/Stories'))
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
Image.MAX_IMAGE_PIXELS = None       # the authors' own scans and figures are large

FULL = 1600          # px: longest side of a photo shown at the reader's full width
HALF = 1000          # px: longest side of a photo shown in a two-up gallery
QUALITY = 82         # JPEG quality


# ---------------------------------------------------------------------------
# What each story needs beyond its text. `start` is the first paragraph of the
# story proper (after the title, the bylines and the affiliations); figures sit
# after the paragraph whose text starts with `after`. Where the draft carries a
# figure's caption as a paragraph of its own, `cap` is how that paragraph starts:
# it becomes the caption, and without an `after` the figure takes its place.
# ---------------------------------------------------------------------------
STORIES = {
    1: dict(
        folder='Glaciers', start=4,
        authors=[('Inés Dussaillant', 'Universidad Adolfo Ibáñez'),
                 ('Shawn Marshall', 'Environment and Climate Change Canada and University of Calgary')],
        # Nine photos came for one to be chosen; Inés Dussaillant writes the footnote for the one
        # used. Until it comes, the caption is the photo's file name and its credit.
        image=dict(src='glaciar-Nef.jpg', out='story-01-nef-glacier.jpg',
                   caption='Nef Glacier. Photo: Inés Dussaillant.',
                   alt='A wide glacier ends in a broken blue ice front at a small muddy lake, between bare slopes '
                       'the ice has left; snow-covered peaks behind.'),
    ),
    2: dict(
        folder='Mountain Observation Systems', start=2,
        authors=[('Maria Shahgedanova', 'University of Reading')],
        figures=[dict(
            after='The Central Asia Mountain Observatory Network', kind='gallery',
            caption='Stations of the Central Asia Mountain Observatory Network (CAMON). Photos: Maria Shahgedanova.',
            items=[
                dict(src='Chon Kyzyl Suu KG CAMON_Shahgedanova.jpg', out='story-02-chon-kyzyl-suu.jpg',
                     aspect=(3, 2), caption='Chon Kyzyl Suu, Kyrgyzstan',
                     alt='A fenced weather station on a mountain meadow, with forested slopes and peaks behind.'),
                dict(src='Mynzhylki KZ CAMON Shahgedanova.JPG', out='story-02-mynzhylki.jpg',
                     aspect=(3, 2), caption='Mynzhylki, Kazakhstan',
                     alt='Weather instruments and masts on a grassy high-mountain slope.'),
                dict(src='Tuyuksu KZ CAMON Shahgedanova.JPG', out='story-02-tuyuksu.jpg',
                     aspect=(3, 2), caption='Tuyuksu, Kazakhstan',
                     alt='An automatic weather station with a solar panel on rocky ground below bare peaks.'),
                dict(src='Ulken Almaty Tuyuksu Observatory KZ CAMON Shahgedanova.JPG', out='story-02-ulken-almaty.jpg',
                     aspect=(3, 2), caption='Ulken Almaty, Tuyuksu Observatory, Kazakhstan',
                     alt='Two people on a gauging platform over a fast mountain stream.'),
            ])],
    ),
    3: dict(
        folder='Elevation Dependent Climate Change', start=2,
        authors=[('Nick Pepin', 'University of Portsmouth')],
        # The author's brief: one photo per zone, stacked as on the mountain (ice at the top),
        # each labelled with its name and approximate elevation range. The ranges are those of
        # the authors' StoryMap "The Melting Snows of Kilimanjaro"; the photos come from its
        # zone folders. Labels are page text, so they stay legible at phone width.
        figures=[dict(
            marker='[Figure: Ecological Zone Mosaic]', kind='zones',
            caption='Kilimanjaro’s ecological zones, from the summit ice fields down to the savannah, '
                    'with their approximate elevation ranges.',
            items=[  # folder, photo, name, range, vertical crop centre (0 top, 1 bottom)
                ('Zone1_IceField', '3_0714S_ 37.3518E.JPG', 'Ice field', 'above 5,600 m', 0.11),
                ('Zone2_Desert', '3_0822S_37_4001E_20221106_1207.jpg', 'Alpine desert', '4,500–5,600 m', 0.55),
                ('Zone3_Moorland', '3_0697S_37_2889E_20221103_1224.jpg', 'Moorland', '3,800–4,500 m', 0.55),
                ('Zone4_GiantHeather', '3_0855S_37_2774E_20221103_0928.jpg', 'Giant heather', '3,000–3,800 m', 0.55),
                ('Zone5_Rainforest', '3_1844S_37_3562E_20221107_1027.jpg', 'Rainforest', '1,800–3,000 m', 0.55),
                ('Zone6_Homegardens', '3_2430S_37_5100E_20221101_1611.jpg', 'Homegardens', '1,200–1,800 m', 0.55),
                ('Zone7_Savannah', '3_3254S_37_2618E_20221108_1616.jpg', 'Savannah', 'below 1,200 m', 0.55),
            ])],
    ),
    4: dict(
        folder='Social Dimensions of Glacier Loss', start=3,
        authors=[('Sofia Lana', 'University of California San Diego'),
                 ('Ignacio Palomo', 'Université Grenoble Alpes')],
        image=dict(src='Planchón Peteroa Complex, Campo Potreros de Cordillera (Lana 2022).jpg',
                   out='story-04-planchon-peteroa.jpg',
                   caption='Planchón Peteroa Complex, Campo Potreros de Cordillera (Lana 2022).',
                   alt='A broad green high-mountain wetland below snow-capped volcanic peaks.'),
        footnotes=True, mark='a',                 # the draft's "a" becomes the asterisk the other stories use
    ),
    5: dict(
        folder='Mountain Water Towers', start=7,
        authors=[('Mark Carey', 'University of Oregon'),
                 ('Holly Moulton', 'College of the Holy Cross'),
                 ('Inés Yanac León', 'Independent scholar, Huaraz, Peru'),
                 ('Heidi Thalman', 'University of Oregon')],
        figures=[
            dict(after='In the upper areas of the glacier-fed Santa River watershed', kind='fig',
                 src='Huerta 4.jpeg', out='story-05-huerta.jpg',
                 caption='Image of a huerta near Peru’s Cordillera Blanca mountains. Photo by Inés Yanac León.',
                 alt='A woman tends a leafy household garden on a slope, with houses and trees behind.'),
            dict(after='Farther downstream on Peru’s desert coast', kind='fig',
                 src='ChavimochicIrrigationAgriculture.JPG', out='story-05-chavimochic.jpg',
                 caption='Image of irrigated agriculture in the desert area of Peru’s coastal Chavimochic Project, '
                         'fed in part by Cordillera Blanca glacier runoff. Photo by Mark Carey.',
                 alt='A concrete canal and large pipes run across bare desert towards a green irrigated valley.'),
        ],
    ),
    6: dict(
        folder='Mountain ecosystems', start=4,
        authors=[('Christian Rixen', 'WSL Institute for Snow and Avalanche Research SLF'),
                 ('Sonja Wipf', 'WSL Institute for Snow and Avalanche Research SLF and Swiss National Park')],
        image=dict(cap='Figure 1: Alpine rock-jasmin', media='word/media/image2.jpg',
                   out='story-06-alpine-rock-jasmin.jpg',
                   alt='A cushion of small pink flowers among bare stone slabs, with glaciated peaks behind.'),
        figures=[
            dict(cap='Figure 2: Dwarf snowbell', kind='fig', media='word/media/image3.jpg',
                 out='story-06-dwarf-snowbell.jpg',
                 alt='A single violet, bell-shaped flower on a bent stem, pushing up through grainy snow.'),
            dict(cap='Figure 3: GLORIA survey', kind='fig', media='word/media/image1.jpg',
                 out='story-06-gloria-survey.jpg',
                 alt='Two people in orange vests on a grassy summit: one measures plants inside a metal frame '
                     'strung with a grid, the other writes them down.'),
        ],
    ),
    7: dict(
        folder='Forests, Soils', start=2, title='Forests, Soils, and Carbon Dynamics in Mountains',   # the draft lost a space
        authors=[('Harald Bugmann', 'ETH Zürich'), ('Samuel Zweifel', 'ETH Zürich'),
                 ('Alvaro G. Gutiérrez', 'Universidad de Chile and Institute of Ecology and Biodiversity (IEB)')],
        # The draft's list is in another order than its citations: 1 (the carbon sink) is Pan et al., fifth in
        # the list, 2 (the area of mountain forest) Kapos et al., first, and so on; each citation fits one paper
        # only. The list is put in the order of the citations. Remove this line once the draft is corrected.
        refs_order=[5, 1, 6, 7, 2, 3, 4, 8],
        figures=[
            dict(cap='Fig. 1: Simulated development', kind='fig', media='word/media/image1.png',
                 out='story-07-stand-basal-area.jpg',
                 alt='Three charts of basal area by tree species from about 2020 to 2120, each with a bar for the potential '
                     'natural vegetation. Under the current climate the stand stays almost all Norway spruce at about 40 '
                     'square metres per hectare; under both warming scenarios it grows to nearly 60, and the natural '
                     'vegetation becomes a mix with silver fir, beech and maple.'),
            dict(cap='Fig. 2: Current ecological models', kind='fig', media='word/media/image2.jpg',
                 out='story-07-araucaria.jpg', after='Key research areas where more information is needed',
                 alt='Araucaria trees along a bare volcanic slope above a blue lake, with a snow-streaked volcano behind.'),
        ],
    ),
    8: dict(
        folder='Adaptation', start=3,
        # The final draft (9 Dec 2026) names one author; Gerard Imani, listed while it was pending, is not on it.
        # No references, figures or photos came with it: the page shows no Bibliography link for it.
        authors=[('Aida Cuni-Sanchez', 'Norwegian University of Life Sciences')],
    ),
    9: dict(
        folder='Impacts cascading hazards', start=4,
        authors=[('Joyce Kimutai', 'Kenya Meteorological Services Authority and World Weather Attribution, '
                                   'Imperial College London')],
        # Its three photos (a weather station, two rain-gauge scenes) came without captions or a
        # credit, so they are held back until the author sends them (27 Nov 2026). To restore
        # them, uncomment these lines and re-run the import.
        # figures=[
        #     dict(after='Managing these interconnected risks requires knowing', kind='fig',
        #          src='IMG_20240110_133710_476.jpg', out='story-09-weather-station.jpg',
        #          box=(0, 0, 1, 0.88),                                  # drops the phone's camera watermark
        #          alt='A fenced automatic weather station on a lawn; its sign reads Kenya Water Security and '
        #              'Climate Resilience Project, Automatic Weather Station, Nzoia Sugar Factory.'),
        #     dict(after='Strengthening mountain observation systems', kind='gallery',
        #          items=[
        #              dict(src='IMG-20240124-WA0030.jpg', out='story-09-rain-gauge-a.jpg', aspect=(3, 4),
        #                   alt='A man checks his phone beside a manual rain gauge in a fenced field.'),
        #              dict(src='IMG_20240111_151857_786.jpg', out='story-09-rain-gauge-b.jpg',
        #                   aspect=(3, 4), centre=(0.5, 0.53),             # the people, without the watermark
        #                   alt='Three people beside a manual rain gauge on a concrete base, one holding its '
        #                       'measuring cylinder; farm machinery behind.'),
        #          ]),
        # ],
    ),
    10: dict(
        folder='Agriculture & food systems', start=3,
        authors=[('Theresa Tribaldos', 'Centre for Development and Environment, University of Bern')],
        figures=[
            dict(cap='Pictured: Potato planting', kind='gallery', items=[
                dict(media='word/media/image2.jpg', out='story-10-ghunsa-plough.jpg', aspect=(6, 5),
                     alt='Two men plough a small field with a pair of yaks beside a wooden house with a stone-slab roof; '
                         'snowy peaks behind.'),
                dict(media='word/media/image1.jpg', out='story-10-ghunsa-planting.jpg', aspect=(6, 5),
                     alt='Neighbours stand along freshly dug rows beside a wooden fence, with bags and bowls of seed potatoes.'),
            ]),
            dict(cap='Pictured: A Suone', kind='fig', src='20180512_115213.jpg', out='story-10-suone.jpg',
                 alt='A narrow irrigation channel with clear water, edged with stones, runs along a steep flowery meadow.'),
        ],
    ),
    11: dict(
        folder='Cultural Landscapes', start=6,
        # The affiliation came with the draft of 8 Dec 2026, below the byline with an address, an e-mail
        # address and an ORCID; the page names the school only, like the other authors' institutions.
        authors=[('Ahmed Shams', 'Henley Business School')],
        # Figure 1 is sharper inside the Word file (1378 px) than in Graphics (602 px).
        image=dict(cap='Figure 1. Historic orchards', media='word/media/image1.jpg', out='story-11-wadi-el-zuweitin.jpg',
                   alt='A stone-walled orchard of green trees in a rocky granite valley, with a bare peak behind '
                       'under a blue sky.'),
        figures=[dict(cap='Figure 2. Mapping the cultural', kind='fig', media='word/media/image2.jpg',
                      out='story-11-cultural-landscape-maps.jpg',
                      alt='Ten small maps of the same mountain area in two rows: mountains and roads, Bedouin localities, '
                          'wells and springs, palm groves, orchards, archaeological sites, chapels and monasteries, sheikh '
                          'tombs and cemeteries, places of historical photographs, and protected-area zones.')],
    ),
    12: dict(
        folder='Gender and Social Equity', start=4,
        authors=[('Mari Oiry Varacca', 'Gustave Eiffel University'), ('Léa Sallenave', 'University of Geneva')],
        # The two photos came with a credit and no caption.
        image=dict(src='@ValentineChauvin_Terrain de Lea Sallenave_Portrait.jpg', out='story-12-above-the-city.jpg',
                   caption='Photo: Valentine Chauvin, from the fieldwork of Léa Sallenave.',
                   alt='A person seen from behind, in an orange climbing helmet and with a coiled rope over the shoulder, '
                       'looks out over a city in a hazy valley.'),
        figures=[dict(after='Other research has explored the history of efforts', kind='fig',
                      src='@Valentine Chauvin_Terrain de Lea Sallenave.jpg', out='story-12-snowshoes.jpg',
                      caption='Photo: Valentine Chauvin, from the fieldwork of Léa Sallenave.',
                      alt='A line of people on snowshoes climbs through a forest under fresh snow.')],
    ),
    13: dict(
        folder='Tourism', start=5,
        authors=[('Emmanuel Salim', 'University of Lausanne and University Toulouse Jean Jaurès'),
                 ('Pamela Bachmann-Vargas', 'Centro de Investigación en Ecosistemas de la Patagonia (CIEP)')],
        figures=[
            dict(after='In 1741, two English travellers', kind='fig', src='Montenvers_Image Credit Emmanuel Salim.jpeg',
                 out='story-13-montenvers.jpg', caption='Montenvers. Photo: Emmanuel Salim.',
                 alt='A red cog-railway train climbs above a deep valley whose glacier has shrunk to a grey, debris-covered '
                     'tongue far below.'),
            dict(after='However, adaptation is sometimes not sufficient', kind='fig',
                 src='Exploradores Glacier_Patagonia_Image credit Iñigo Irarrázaval.png', out='story-13-exploradores.jpg',
                 box=(0.06, 0.05, 0.94, 0.95),                             # without the dark corners of the aircraft window
                 caption='Exploradores Glacier, Patagonia. Photo: Iñigo Irarrázaval.',
                 alt='A broad glacier tongue from the air, its lower end breaking up into debris, meltwater ponds and a lake.'),
        ],
    ),
    14: dict(
        folder='Demographic Change', start=3,
        authors=[('Amina Maharjan', 'International Centre for Integrated Mountain Development (ICIMOD)')],
        figures=[
            dict(cap='Figure 1. Migration destinations', kind='fig', media='word/media/image1.png',
                 out='story-14-migration-destinations.jpg',
                 alt='Dotted arrows lead from one municipality on a map of Nepal to the USA, the UK, the Gulf countries, '
                     'India, Japan, Malaysia and Australia; many other districts of Nepal are coloured as destinations too.'),
            # each file holds both years side by side, with its title drawn in: cut apart, the years are page text
            dict(after='Internal migration, particularly rural-to-urban', kind='gallery',
                 caption='Two municipalities in the Kathmandu Valley in 2003 and 2025. Images: Google Earth.',
                 items=[
                     dict(src='Google Earth image 2003 and 2025 for Gokarnewar Municipality in Kathmandu Valley.png',
                          px=(36, 123, 945, 792), out='story-14-gokarneshwor-2003.jpg', caption='Gokarneshwor, 2003',
                          alt='Satellite image: scattered houses among fields beside a road.'),
                     dict(src='Google Earth image 2003 and 2025 for Gokarnewar Municipality in Kathmandu Valley.png',
                          px=(1004, 123, 1899, 792), out='story-14-gokarneshwor-2025.jpg', caption='Gokarneshwor, 2025',
                          alt='The same place, almost completely covered with buildings.'),
                     dict(src='Google Earth image 2003 and 2025 for Nagarjun Municipality in Kathmandu Valley.png',
                          px=(16, 80, 892, 917), out='story-14-nagarjun-2003.jpg', caption='Nagarjun, 2003',
                          alt='Satellite image: open farmland with a few clusters of houses.'),
                     dict(src='Google Earth image 2003 and 2025 for Nagarjun Municipality in Kathmandu Valley.png',
                          px=(996, 80, 1871, 917), out='story-14-nagarjun-2025.jpg', caption='Nagarjun, 2025',
                          alt='The same place as a dense town, with fields left only at its edges.'),
                 ]),
        ],
    ),
    15: dict(
        folder='Conflict', start=6,
        # the draft sets its question as a second heading under the title
        title='When War Reaches the Mountains: What Can the Carpathians Teach Us About Cooperation, Recovery, '
              'and Peacebuilding?',
        authors=[('Mariana Melnykovych', 'Bern University of Applied Sciences (HAFL) and Science for the Carpathians (S4C)')],
        image=dict(cap='Pictured: The Ukrainian Carpathians', src='vitalik-zhtvE8s2Hxo-unsplash.jpg',
                   out='story-15-ukrainian-carpathians.jpg',
                   alt='View from a rocky, grassy ridge over a valley with a small lake, forested slopes and rounded '
                       'mountain ranges fading into haze.'),
    ),
    16: dict(
        folder='Urbanisation', start=5,
        authors=[('Tzu-Hsin Karen Chen', 'University of Washington'), ('Karen Seto', 'Yale University')],
        # No figure came with it: its Graphics folder holds the two papers it draws on.
    ),
    17: dict(
        folder='Indigenous and Local Knowledge', start=5,
        authors=[('Nand Kishor Agrawal', 'Forest & Biodiversity Management in the Himalaya (Nagaland) Project (FBMP)'),
                 ('Supongnukshi', 'Department of Environment, Forests & Climate Change, Government of Nagaland'),
                 ('S. Chonbenthung Kikon', 'Forest & Biodiversity Management in the Himalaya (Nagaland) Project (FBMP)')],
        # Three of its photos, chosen and ordered by the editor; the captions are their file names. None shows a
        # credit; the first file is marked "John A Wright, All Rights Reserved" inside, the others name nobody. The last
        # file's name says the campaign was organized by churches, its banner says by Wokha Forest Division, so the
        # caption names neither until the authors confirm.
        image=dict(src='Female Amur falcon.jpg', out='story-17-female-amur-falcon.jpg',
                   caption='Female Amur falcon.',
                   alt='A falcon seen from below in flight, wings and tail spread wide, its pale breast streaked with black.'),
        figures=[
            dict(after='Every autumn, one of the world', kind='fig',
                 src='Falcons perching on power transmission lines.JPG', out='story-17-falcons-on-power-lines.jpg',
                 caption='Falcons perching on power transmission lines.',
                 alt='Hundreds of small falcons sit side by side along a power line against a grey-blue sky, with others '
                     'flying around it.'),
            dict(after='What happened next tells a much larger story', kind='fig',
                 src='Signature campaign to protect the falcons, organized by churches.JPG', out='story-17-signature-campaign.jpg',
                 caption='Signature campaign to protect the falcons.',
                 alt='A woman signs a large banner on a wall that reads We welcome our winged visitor and shows a falcon; '
                     'a girl and a man look on.'),
        ],
    ),
    18: dict(
        folder='Land Tenure', start=4,
        authors=[('Glenn Hunt', 'Centre for Development and Environment, University of Bern'),
                 ('Athong Makury', 'Regional Center for Social Science and Sustainable Development, Chiang Mai University')],
        # The caption is the authors' own, from the Word file beside the chart. The chart there is the first panel
        # of Fig6.tif, taken from that file because it is sharper. The two aerial photos of Layshi came without a
        # caption or a credit and are held back.
        figures=[dict(after='Crucially, resilience in these mountain landscapes', kind='fig', src='Fig6.tif',
                      box=(0.0, 0.0, 0.328, 0.336), out='story-18-vegetables.jpg',
                      caption='Different parts of the landscape contribute to the same livelihood needs. Community scoring '
                              'shows that vegetables are sourced from gardens, <em>jhum</em> fields, fallows and other land '
                              'uses, helping spread risk across the landscape.',
                      alt='Bar chart, score for vegetables from 0 to 5 by land use: jhum field about 3.6, home garden 3.4, '
                          'paddy or terrace 2.5, jhum fallow 2.4, old-growth forest 2.3, orchard 1.9, timber forest 0.9, '
                          'bee rock 0.3.')],
    ),
    19: dict(
        folder='Energy Security', start=4,
        authors=[('Marc Landry', 'Austrian Marshall Plan Center for European Studies, LSU New Orleans'),
                 ('Yan Zhong', 'University of Geneva')],
        # Captions and credits: the authors' Word file for the historical picture, the file names for the rest.
        # The draft's first picture ('Landry 1 Goering.jpg', the 1938 Kaprun groundbreaking) is left out on purpose
        # (decision of 7 Dec 2026): do not add it back.
        figures=[
            dict(after='The intensive use of fossil fuels', kind='fig', src='Landry 2 white coal.jpg',
                 out='story-19-white-coal.jpg',
                 caption='Allegorical depiction of “white coal” (“houille blanche”), the newly valuable energy resource '
                         'streaming down from the peaks of the Alps. Source: Alfons Mucha, ca. 1905. Courtesy of the Maison '
                         'Bergès-Département de l’Isère (France).',
                 alt='Dark painting: a seated man in a suit, his hand on a machine wheel, while a pale veiled figure of '
                     'falling water leans over his shoulder.'),
            dict(after='On the night of 3 October 2023', kind='fig',
                 src='2023_Sikkim GLOF_Drone image from the site of the Teesta III dam in Sikkim, looking towards Chungthang '
                     'town. Image by Praful Rao of Save the Hills.jpg', out='story-19-teesta-iii.jpg',
                 caption='Drone image from the site of the Teesta III dam in Sikkim, looking towards Chungthang town, 2023. '
                         'Image by Praful Rao of Save the Hills.',
                 alt='A river runs through a wide scar of mud and rubble between forested slopes; only parts of the dam’s '
                     'concrete works are left at its sides.'),
            dict(after='It was not an isolated event', kind='fig',
                 src='2021_Chamoli_Destroyed Tapovan Vishnugad hydroelectric plant after devastating debris flow_Image by '
                     'Irfan Rashid, Department of Geoinformatics, University of Kashmir.jpg', out='story-19-tapovan.jpg',
                 caption='Destroyed Tapovan Vishnugad hydroelectric plant after the devastating debris flow, Chamoli, 2021. '
                         'Image by Irfan Rashid, Department of Geoinformatics, University of Kashmir.',
                 alt='A barrage half buried in grey sediment in a mountain valley, with excavators at work in front of it.'),
            dict(after='It was not an isolated event', kind='fig', src='2026_Rasuwa_Rasuwagadhi Hydropower_@Google Earth.jpg',
                 out='story-19-rasuwagadhi.jpg',
                 caption='Rasuwagadhi hydropower plant on 2 January and 29 September 2026. Images: Google Earth, Pléiades.',
                 alt='Two satellite images of the same river bend: in January with the plant’s buildings beside a narrow '
                     'river, in September with the valley floor buried under debris and the plant gone.'),
        ],
    ),
    20: dict(
        folder='Mountains in Global', start=3,
        authors=[('Amlan Mishra', 'International Centre for Integrated Mountain Development (ICIMOD)')],
        # Figure 1 is the staircase inside the Word file (Graphics holds the same drawing as Figure2_Staircase.svg).
        # The timeline in Graphics (602 px wide) is not in the text and is held back.
        figures=[dict(cap='Figure 1. A conceptual view', kind='fig', media='word/media/image1.png',
                      out='story-20-recognition-to-delivery.jpg',
                      alt='Four steps rising from left to right. Named: mountains appear in IPCC reports, COP decisions '
                          'and the SDGs; largely achieved. Measured: mountain-relevant indicators and transparency '
                          'systems; in progress. Funded: adaptation finance that reaches high-risk mountain areas; the '
                          'widest gap. Acted on: resilience delivered on the ground for mountain communities; the real '
                          'test. The first two steps are solid, the last two hatched.')],
    ),
    21: dict(
        folder='Legal Action', start=7,
        authors=[('Christian Huggel', 'University of Zurich'), ('Lukas U. Arenson', 'BGC Engineering'),
                 ('Wilfried Haeberli', 'University of Zurich'), ('Martin Mergili', 'University of Graz'),
                 ('Randy Muñoz', 'University of Zurich'), ('Roda Verheyen', 'Rechtsanwälte Günther'),
                 ('Noah Walker-Crawford', 'Imperial College London and London School of Economics')],
        image=dict(src='Cover image_Lake Palcacocha with siphons in place_Image credit Christian Huggel.JPG',
                   out='story-21-palcacocha.jpg',
                   caption='Lake Palcacocha with siphons in place. Photo: Christian Huggel.',
                   alt='Workers in orange vests among large black siphon pipes on the shore of a glacial lake '
                       'below ice-covered peaks.'),
        figures=[dict(
            heading='Figure', kind='fig', media='word/media/image1.png', out='story-21-network.jpg',
            alt='Diagram linking Lake Palcacocha to GLOF risks, fresh water and the local population, and to '
                'rock and ice avalanches, lake monitoring, government agencies, scientific and legal experts, '
                'the legal case Lliuya vs RWE, and greenhouse gas emissions and climate change.')],
    ),
    22: dict(
        folder='Mountains and the Arts', start=6,
        authors=[('Olivier Dangles', 'CEFE, IRD, Univ Montpellier and WasiLab, PUCE, Quito'),
                 ('Paula Terán Ospina', 'Independent artist, biologist and educator, Quito')],
        figures=[dict(cap='Figure 1: In the aquatic', kind='fig', after='The new Tableau Physique explores',
                      src='8. Chimborazo_aquatic humbolt figure high res.jpg', out='story-22-aquatic-tableau-physique.jpg',
                      alt='Drawing in the manner of Humboldt, titled in French Géographie des poissons équinoxiaux: a '
                          'snow-capped volcano in cross-section, its left side with rivers and forest, its right side with '
                          'nineteen fishes placed by elevation; a scale runs from minus 500 to 6,500 metres, and fish fly '
                          'from the crater of a smaller, smoking volcano.')],
        # chimbo2.jpg, a photo of the mountain, came without a caption or a credit and is held back.
    ),
    23: dict(
        folder='Future scenarios', start=6,
        authors=[('Rob Marchant', 'University of York and Mahidol University'),
                 ('Lucy Waruingi', 'African Conservation Centre, Nairobi'),
                 ('John Supuk', 'Community Chief, Amboseli, Kenya')],
        # The author asked for every figure, where the text has it.
        figures=[
            dict(cap='Figure 1. Kilimanjaro', kind='fig', media='word/media/image1.jpg', out='story-23-wildebeest.jpg',
                 alt='Wildebeest graze on a golden plain below the broad, flat-topped mass of Kilimanjaro.'),
            dict(cap='Figure 2. Block schematic', kind='fig', src='Kilimanjaro.svg', out='story-23-block-schematic.jpg',
                 alt='Block drawing: rain falls on the clouded forest belt of Kilimanjaro, seeps down and flows through the '
                     'rock below the plain to swamps where elephants, hippos and cattle gather; a borehole, homesteads, '
                     'a lodge and an airstrip stand on the plain.'),
            dict(cap='Figure 3. Melting ice', kind='fig', media='word/media/image4.jpg', out='story-23-ice-wall.jpg',
                 alt='A vertical, grooved wall of ice on the summit, partly in shadow, above a sea of cloud.'),
            dict(cap='Figure 4. Kilimanjaro', kind='fig', media='word/media/image2.jpg', out='story-23-montane-forest.jpg',
                 alt='A tangle of mossy trunks and hanging roots in misty montane forest.'),
            dict(cap='Figure 5. Wetlands', kind='fig', media='word/media/image5.jpg', out='story-23-amboseli-buffalo.jpg',
                 alt='A buffalo with a white egret on its back stands in shallow water at dusk, the mountain in cloud behind.'),
            dict(cap='Figure 6. The lower slopes', kind='fig', media='word/media/image3.jpg', out='story-23-farmer.jpg',
                 alt='A farmer with a sprayer on their back walks through a planted field below acacias and Kilimanjaro.'),
        ],
    ),
    24: dict(
        folder='Snow Dynamics', start=5,
        authors=[('Wolfgang Schöner', 'University of Graz'), ('Carlo Marin', 'Eurac Research'),
                 ('Mariano Masiokas', 'Argentinean Institute for Snow, Ice and Environmental Research (IANIGLA), CONICET')],
        # The two Unsplash photos came without a caption or a place in the text: the captions are their credits,
        # from the file names, and where they sit is the editor's choice.
        image=dict(src='simon-SD68VmEjzdA-unsplash.jpg', out='story-24-snowfall.jpg', caption='Photo: Simon/Unsplash.',
                   alt='Snow falls on a white valley floor with a small wooden hut and snow-laden trees, below '
                       'mountains half hidden in cloud.'),
        figures=[
            dict(after='The Alps provide another striking example', kind='fig',
                 src='tamas-tuzes-katai-Yz5BaPVxxdQ-unsplash.jpg', out='story-24-snowy-ridges.jpg',
                 caption='Photo: Tamas Tuzes-Katai/Unsplash.',
                 alt='Snow-covered mountain ridges with dark rock showing through, under a grey sky.'),
            dict(cap='Figure 1. The sensitivity', kind='fig', src='Snow Dynamics_Graphic 1.png',
                 out='story-24-snow-depth-sensitivity.jpg',
                 alt='Four line charts, one per elevation band (0–500, 500–1,000, 1,000–1,500 and above 1,500 metres), '
                     'of snow depth as a percentage of normal against a temperature anomaly from −2 to 5 °C, each for 80, '
                     '100 and 120 per cent of normal precipitation. In the lowest band snow depth falls to zero at about '
                     '3 °C of warming; in the highest it declines only gradually, and precipitation makes more '
                     'difference.'),
        ],
    ),
    25: dict(
        folder='Permafrost', start=6,
        authors=[('Wilfried Haeberli', 'University of Zurich'), ('Lukas U. Arenson', 'BGC Engineering'),
                 ('Pratima Pandey', 'Indian Institute of Remote Sensing, ISRO')],
        image=dict(cap='Figure 1: The rock-ice avalanche',
                   src='Fig 1_Mountain Permafrost and the Blatten Catastrophe 2025_A Wake-Up Call_Haeberli, Arenson, Pandey.jpg',
                   out='story-25-blatten.jpg',
                   alt='Aerial view of a snow-capped peak whose flank has collapsed: a broad brown track of rock and ice '
                       'runs down into the green valley floor and buries it.'),
        figures=[
            dict(cap='Figure 2: (a) Glaciers', kind='fig',
                 src='Fig 2_Mountain Permafrost and the Blatten Catastrophe 2025_A Wake-Up Call_Haeberli, Arenson, Pandey.png',
                 out='story-25-karakoram-permafrost.jpg',
                 alt='Three panels: (a) a Google Earth view of glaciers, rock glaciers and two small lakes among bare '
                     'peaks above Sumur in Ladakh; (b) and (c) two maps of the same area coloured by modelled permafrost, '
                     'which covers most of the terrain except the valley floor.'),
            dict(cap='Figure 3: Chamlang', kind='fig',
                 src='Fig 3_Mountain Permafrost and the Blatten Catastrophe 2025_A Wake-Up Call_Haeberli, Arenson, Pandey.png',
                 out='story-25-chamlang.jpg',
                 alt='A Google Earth view of steep, snow-streaked rock walls rising above two new glacial lakes, one '
                     'turquoise and one dark blue.'),
        ],
    ),
}


# ---------------------------------------------------------------------------
# reading the drafts
# ---------------------------------------------------------------------------
def paragraphs(z):
    """The document's non-empty paragraphs, keeping bold, italic and superscript runs."""
    root = ET.fromstring(z.read('word/document.xml'))
    out = []
    for p in root.iter(W + 'p'):
        ppr = p.find(W + 'pPr')
        numbered = ppr is not None and ppr.find(W + 'numPr') is not None
        runs, notes = [], 0
        for r in p.iter(W + 'r'):
            rpr = r.find(W + 'rPr')
            bold = italic = sup = False
            if rpr is not None:
                b = rpr.find(W + 'b'); bold = b is not None and b.get(W + 'val') not in ('0', 'false')
                i = rpr.find(W + 'i'); italic = i is not None and i.get(W + 'val') not in ('0', 'false')
                v = rpr.find(W + 'vertAlign'); sup = v is not None and v.get(W + 'val') == 'superscript'
            text = ''.join((t.text or '') for t in r.iter(W + 't'))
            if r.find(W + 'tab') is not None:
                text += ' '
            if r.find(W + 'footnoteReference') is not None:
                runs.append(('\0', bold, italic, True))           # a footnote mark: resolved below
                continue
            if text:
                runs.append((text, bold, italic, sup))
        # a footnote mark followed by a superscript (story 4's "a") is the author's own mark;
        # otherwise it is numbered the way Word numbers it
        fixed = []
        for j, run in enumerate(runs):
            if run[0] == '\0':
                if j + 1 < len(runs) and runs[j + 1][3]:
                    continue
                notes += 1
                run = (str(notes), run[1], run[2], True)
            fixed.append(run)
        runs = fixed
        txt = ''.join(t for t, *_ in runs)
        if txt.strip():
            bold_only = all(b for t, b, *_ in runs if t.strip())
            out.append(dict(runs=runs, text=txt.strip(), numbered=numbered, heading=bold_only))
    return out


def footnotes(z):
    if 'word/footnotes.xml' not in z.namelist():
        return []
    root = ET.fromstring(z.read('word/footnotes.xml'))
    out = []
    for fn in root.iter(W + 'footnote'):
        if fn.get(W + 'type') in ('separator', 'continuationSeparator', 'continuationNotice'):
            continue
        runs = []
        for r in fn.iter(W + 'r'):
            rpr = r.find(W + 'rPr')
            italic = sup = False
            if rpr is not None:
                i = rpr.find(W + 'i'); italic = i is not None and i.get(W + 'val') not in ('0', 'false')
                v = rpr.find(W + 'vertAlign'); sup = v is not None and v.get(W + 'val') == 'superscript'
            text = ''.join((t.text or '') for t in r.iter(W + 't'))
            if text:
                runs.append((text, False, italic, sup))
        if runs:
            out.append(runs)
    return out


SUP = '⁰¹²³⁴⁵⁶⁷⁸⁹'
CITE = re.compile(r'(?<!\bm)(?<!\bkm)[' + SUP + r']+(?:[˒,⁻–\-][' + SUP + r']+)*')   # not the m³ of a volume


def to_html(runs):
    """Runs to inline HTML: <sup> for superscripts, <em> for italics; citations normalised."""
    s = ''
    for t, b, i, sup in runs:
        e = html.escape(t, quote=False)
        if sup:
            e = '<sup>' + e.strip() + '</sup>'
        elif i and e.strip():
            lead, core, tail = re.match(r'(\s*)(.*?)(\s*)$', e, re.S).groups()
            e = lead + '<em>' + core + '</em>' + tail
        s += e
    s = re.sub(r'</em>(\s*)<em>', r'\1', s).replace('</sup><sup>', '')
    s = CITE.sub(lambda m: '<sup>' + m.group(0).translate(str.maketrans(SUP + '˒⁻', '0123456789,–')) + '</sup>', s)
    s = s.replace('</sup><sup>', '')
    s = re.sub(r'</sup>(?=[A-Za-z])', '</sup> ', s)                 # "…Andes.¹¹˒¹²In the face" lost its space
    s = re.sub(r"(?<=[A-Za-z])'(?=[A-Za-z])", '’', s)              # straight apostrophes inside words
    s = re.sub(r' {2,}', ' ', s)
    return s.strip()


def strip_wrapping_em(s):
    m = re.fullmatch(r'<em>(.*)</em>', s, re.S)
    return m.group(1) if m and '<em>' not in m.group(1) else s


URL = re.compile(r'https?://[^\s<]+|\bdoi:\s*10\.\d{4,9}/[^\s<]+|(?<![/\w.])10\.\d{4,9}/[^\s<]+', re.I)


def linkify(s):
    def sub(m):
        u = m.group(0)
        tail = ''
        while u and u[-1] in '.,;:':
            tail = u[-1] + tail; u = u[:-1]
        if u.endswith(')') and u.count('(') < u.count(')'):
            tail = ')' + tail; u = u[:-1]
        href = u if u.lower().startswith('http') else 'https://doi.org/' + re.sub(r'^doi:\s*', '', u, flags=re.I)
        return f'<a href="{href}" target="_blank" rel="noopener">{u}</a>{tail}'
    return URL.sub(sub, s)


# ---------------------------------------------------------------------------
# the photographs
# ---------------------------------------------------------------------------
def to_srgb(im):
    icc = im.info.get('icc_profile')
    if icc:
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            if 'srgb' not in ImageCms.getProfileDescription(src).lower():
                return ImageCms.profileToProfile(im, src, ImageCms.createProfile('sRGB'), outputMode='RGB')
        except (ImageCms.PyCMSError, OSError):
            pass
    return im


def photo(im, out, longest, aspect=None, centre=(0.5, 0.5), box=None, px=None):
    if px:                                        # a crop in pixels: one panel out of a larger picture
        im = im.crop(px)
    im = to_srgb(ImageOps.exif_transpose(im))
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        flat = Image.new('RGB', im.size, 'white'); flat.paste(im, mask=im.split()[-1]); im = flat
    im = im.convert('RGB')
    if box:
        w, h = im.size
        im = im.crop((round(box[0] * w), round(box[1] * h), round(box[2] * w), round(box[3] * h)))
    if aspect:
        im = ImageOps.fit(im, (im.width, round(im.width * aspect[1] / aspect[0]))
                          if im.width * aspect[1] / aspect[0] <= im.height
                          else (round(im.height * aspect[0] / aspect[1]), im.height),
                          Image.LANCZOS, centering=centre)
    im.thumbnail((longest, longest), Image.LANCZOS)
    IMAGES.mkdir(exist_ok=True)
    im.save(IMAGES / out, 'JPEG', quality=QUALITY, optimize=True, progressive=True)   # no EXIF, GPS or XMP carried
    check = Image.open(IMAGES / out)
    assert not check.getexif() and 'xmp' not in check.info, out
    return dict(src='images/' + out, w=im.width, h=im.height)


def drawing(svg):
    """A vector figure as a picture, drawn by Chrome at twice the size the page needs.
    Its fonts have to be installed on this computer (Open Sans for the block drawing)."""
    spec = importlib.util.spec_from_file_location('clipwebp', ROOT / 'tools' / 'make-clip-webp.py')
    clips = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(clips)
    w, h = clips.size_of(svg)
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / 'drawing.png'
        clips.render(svg, png, 2 * FULL, round(2 * FULL * h / w), Path(tmp))
        return Image.open(png).convert('RGB')


def graphics(folder):
    return folder / 'Graphics'


# ---------------------------------------------------------------------------
# one story
# ---------------------------------------------------------------------------
# Names that keep their capital in a title or a subheading; add to the list when one brings a new name.
NAMES = {'Kenya', 'Palcacocha', 'Blatten', 'Mount', 'Sinai', 'Hindu', 'Kush', 'Himalaya', 'Kilimanjaro', 'Andes',
         'Chimborazo', 'Humboldt', 'Tableau', 'Physique', 'Naga', 'Hills', 'Nagaland', 'Indigenous', 'Europe',
         'Nepal', 'Langtang', 'Lirung', 'August', 'Carpathians', 'Russian', 'Ukraine', 'Himalayan', 'Alps', 'Rio',
         'Kalapatthar', 'Paris'}


def sentence_case(title):
    """The drafts capitalise every word of a title or a subheading; the page sets it as a sentence:
    a capital on the first word, on the first after a colon or a question mark, and on names."""
    title = re.sub(r"(?<=[A-Za-z])'(?=[A-Za-z])", '’', title)
    out, start = [], True
    for w in title.split(' '):
        core = re.sub(r'’s$', '', w.strip('“”‘’"\'?!.,:;()'))
        if not (start or core in NAMES or (core.isupper() and len(core) > 1)):   # a lone "A" is a word, not an acronym
            w = w.lower()
        elif start:                                               # "Twenty-Five" to "Twenty-five"
            w = re.sub(r'(?<=-)([A-Z])(?=[a-z])', lambda m: m.group(1).lower(), w)
        out.append(w)
        start = w.endswith((':', '?'))
    return ' '.join(out)


def build(num, cfg):
    folder = next(p for p in BOOK.iterdir() if re.sub(r'^\d+\.\s*', '', p.name).startswith(cfg['folder']))
    docx = next(p for p in folder.glob('*.docx') if not p.name.startswith('~$'))
    z = zipfile.ZipFile(docx)
    ps = paragraphs(z)
    title = cfg.get('title', ps[0]['text'])
    title = html.escape(sentence_case(title), quote=False)

    # the numbered references, and a "Further reading" list after them or in their place
    heads = [i for i, p in enumerate(ps) if p['heading'] and
             p['text'].rstrip('s').lower() in ('reference', 'further reading')]
    story, refs_p, more_p = ps[cfg['start']:(heads[0] if heads else len(ps))], [], []   # some drafts have no list
    for i, j in zip(heads, heads[1:] + [len(ps)]):
        if ps[i]['text'].lower().startswith('ref'):
            refs_p = ps[i + 1:j]
        else:
            more_p = ps[i + 1:j]
    if 'refs_order' in cfg:
        refs_p = [refs_p[n - 1] for n in cfg['refs_order']]

    def caption(f):
        """A figure's caption: from the table, or the draft's own paragraph; its "Figure 1" stays, as the text cites it."""
        if 'cap' not in f:
            return f.get('caption', '')
        p = next(p for p in ps if p['text'].startswith(f['cap']))
        s = to_html(p['runs'])
        if re.fullmatch(r'\s*(?:<em>.*?</em>\s*)+', re.sub(r'<sup>[^<]*</sup>', '', s), re.S):
            s = s.replace('<em>', '').replace('</em>', '')    # set all in italics, broken only by its citations
        return re.sub(r'^Pictured:\s*', '', strip_wrapping_em(s))

    def picture(f):
        if f.get('src', '').endswith('.svg'):
            return drawing(graphics(folder) / f['src'])
        return Image.open(io.BytesIO(z.read(f['media'])) if 'media' in f else graphics(folder) / f['src'])

    def figure(f):
        if f['kind'] == 'gallery':
            items = []
            for it in f['items']:
                d = photo(picture(it), it['out'], HALF, aspect=it.get('aspect'),
                          centre=it.get('centre', (0.5, 0.5)), px=it.get('px'))
                d.update(alt=it['alt'], caption=it.get('caption', ''))
                items.append(d)
            return dict(t='gallery', items=items, caption=caption(f))
        if f['kind'] == 'zones':
            items = []
            for j, (zf, name_, label, rng, cy) in enumerate(f['items'], 1):
                slug = re.sub(r'[^a-z]+', '-', label.lower()).strip('-')
                d = photo(Image.open(graphics(folder) / zf / name_), f'story-03-zone-{j}-{slug}.jpg', HALF,
                          aspect=(3, 1), centre=(0.5, cy))
                d.update(name=label, range=rng)
                items.append(d)
            return dict(t='zones', items=items, caption=f.get('caption', ''))
        d = photo(picture(f), f['out'], FULL, box=f.get('box'))
        return dict(t='fig', alt=f['alt'], caption=caption(f), **d)

    figs = cfg.get('figures', [])
    body, notes, tail = [], [], []
    k = 0
    while k < len(story):
        p = story[k]
        text = p['text']
        hit = [f for f in figs if f.get('marker') == text]
        if hit:
            body.append(figure(hit[0])); k += 1; continue
        hit = [f for f in figs + [cfg.get('image', {})] if 'cap' in f and text.startswith(f['cap'])]
        if hit:                                                   # a caption of its own: the figure, unless it goes elsewhere
            if hit[0] in figs and 'after' not in hit[0]:
                body.append(figure(hit[0]))
            k += 1; continue
        hit = [f for f in figs if f.get('heading') == text and p['heading']]
        if hit:                                                   # "Figure" + "Figure caption: …"
            f = dict(hit[0])
            nxt = story[k + 1]['text'] if k + 1 < len(story) else ''
            if nxt.lower().startswith('figure caption:'):
                f['caption'] = re.sub(r'^(?:<[^>]+>)*\s*figure caption:\s*', '', to_html(story[k + 1]['runs']),
                                      flags=re.I)
                k += 1
            tail.append(figure(f)); k += 1; continue
        if text.startswith('*') or text.lower().startswith('note:'):
            notes.append(dict(t='note', x=strip_wrapping_em(to_html(p['runs'])))); k += 1; continue
        if p['heading']:
            body.append(dict(t='sub', x=html.escape(sentence_case(text), quote=False))); k += 1; continue
        body.append(dict(t='p', x=to_html(p['runs'])))
        for f in figs:
            if f.get('after') and text.startswith(f['after']):
                body.append(figure(f))
        k += 1

    if cfg.get('footnotes'):
        for runs in footnotes(z):
            notes.append(dict(t='note', x=strip_wrapping_em(to_html(runs))))

    if cfg.get('mark'):                           # the author's own footnote mark, set as * like the rest
        own = '<sup>%s</sup>' % cfg['mark']
        for b in body:
            if 'x' in b:
                b['x'] = b['x'].replace(own, '*')
        for b in notes:
            b['x'] = re.sub('^' + re.escape(own) + r'\s*', '*', b['x'])

    lead = strip_wrapping_em(body.pop(0)['x'])    # a standfirst set in italics: the page sets it larger instead
    refs, n = [], 0
    for p in refs_p:
        m = re.match(r'\s*(\d+)\.\s*', p['text'])
        n = int(m.group(1)) if m else n + 1
        x = to_html(p['runs'])
        if m:
            x = re.sub(r'^\s*\d+\.\s*', '', x, count=1)
        refs.append(dict(n=n, x=linkify(strip_wrapping_em(x))))

    more = [dict(x=linkify(strip_wrapping_em(to_html(p['runs'])))) for p in more_p]

    entry = dict(num=num, title=title, authors=cfg['authors'], lead=lead,
                 body=body + tail + notes, refs=refs, more=more, source=docx.name)
    if 'image' in cfg:
        im = cfg['image']
        entry['image'] = dict(photo(picture(im), im['out'], FULL), alt=im['alt'], caption=caption(im))
    report(entry)
    return entry


def report(e):
    """Do the in-text citations and the reference list agree?"""
    cited = set()
    for b in [dict(x=e['lead'])] + e['body']:
        for s in re.findall(r'<sup>([^<]*)</sup>', b.get('x', '')):
            for part in re.split(r'[,\s]+', s):
                r = re.match(r'^(\d+)(?:[–-](\d+))?$', part)
                if r:
                    a, z = int(r.group(1)), int(r.group(2) or r.group(1))
                    cited.update(range(a, z + 1))
    listed = {r['n'] for r in e['refs']}
    figs = sum(1 for b in e['body'] if b['t'] in ('fig', 'gallery', 'zones'))
    print(f"story {e['num']:2d}: {len(e['body']):2d} blocks, {figs} figures, {len(e['refs']):2d} references"
          + (f", {len(e['more'])} for further reading" if e['more'] else '')
          + (f"; cited but not listed {sorted(cited - listed)}" if cited - listed else '')
          + (f"; listed but never cited {sorted(listed - cited)}" if listed - cited else ''))


# ---------------------------------------------------------------------------
# writing stories-data.js
# ---------------------------------------------------------------------------
def js(s):
    return "'" + s.replace('\\', '\\\\').replace("'", "\\'").replace('\n', ' ') + "'"


def js_obj(d, keys):
    parts = []
    for k in keys:
        if k not in d:
            continue
        v = d[k]
        parts.append(f'{k}: ' + (js(v) if isinstance(v, str) else str(v)))
    return '{ ' + ', '.join(parts) + ' }'


def entry_js(e, kept):
    L = ['  {',
         f"    // imported from \"{e['source']}\" by tools/import-stories.py: re-running it overwrites this entry",
         f"    num: {e['num']},",
         f"    title: {js(e['title'])},"]
    L += [f'    {k}: {v},' for k, v in kept]
    L.append('    authors: [')
    L += [f"      {{ name: {js(n)}, institution: {js(i)} }}" + (',' if j < len(e['authors']) - 1 else '')
          for j, (n, i) in enumerate(e['authors'])]
    L += ['    ],', "    status: 'draft',"]
    if 'image' in e:
        L.append('    image: ' + js_obj(e['image'], ['src', 'w', 'h', 'alt', 'caption']) + ',')
    L.append(f"    lead: {js(e['lead'])},")
    L.append('    body: [')
    blocks = []
    for b in e['body']:
        if b['t'] == 'fig':
            blocks.append('      ' + js_obj(b, ['t', 'src', 'w', 'h', 'alt', 'caption']))
        elif b['t'] == 'gallery':
            items = ',\n'.join('        ' + js_obj(it, ['src', 'w', 'h', 'alt', 'caption']) for it in b['items'])
            blocks.append("      { t: 'gallery', items: [\n" + items + '\n      ]'
                          + (f", caption: {js(b['caption'])}" if b['caption'] else '') + ' }')
        elif b['t'] == 'zones':
            items = ',\n'.join('        ' + js_obj(it, ['src', 'w', 'h', 'name', 'range']) for it in b['items'])
            blocks.append("      { t: 'zones', items: [\n" + items + '\n      ]'
                          + (f", caption: {js(b['caption'])}" if b['caption'] else '') + ' }')
        else:
            blocks.append(f"      {{ t: '{b['t']}', x: {js(b['x'])} }}")
    L.append(',\n'.join(blocks))
    L.append('    ],')
    L.append('    refs: [')
    L.append(',\n'.join(f"      {{ n: {r['n']}, x: {js(r['x'])} }}" for r in e['refs']))
    L.append('    ]' + (',' if e['more'] else ''))
    if e['more']:
        L.append('    further: [')
        L.append(',\n'.join(f"      {{ x: {js(r['x'])} }}" for r in e['more']))
        L.append('    ]')
    L.append('  }')
    return '\n'.join(L)


def objects(src, start):
    """Spans of the top-level { … } objects in the array that opens at `start`."""
    spans, depth, i, q = [], 0, start, None
    while i < len(src):
        ch = src[i]
        if q:
            if ch == '\\':
                i += 2; continue
            if ch == q:
                q = None
        elif ch in '\'"`':
            q = ch
        elif ch == '/' and src[i + 1] == '/':
            i = src.index('\n', i); continue
        elif ch == '/' and src[i + 1] == '*':
            i = src.index('*/', i) + 2; continue
        elif ch == '{':
            depth += 1
            if depth == 1:
                s0 = i
        elif ch == '}':
            depth -= 1
            if depth == 0:
                spans.append((s0, i + 1))
        elif ch == ']' and depth == 0:
            break
        i += 1
    return spans


def write(entries):
    src = DATA.read_text()
    start = src.index('const STORIES = [') + len('const STORIES = [')
    for s0, s1 in reversed(objects(src, start)):
        obj = src[s0:s1]
        num = int(re.search(r'\bnum:\s*(\d+)', obj).group(1))
        if num not in entries:
            continue
        kept = []
        for k in ('slug', 'share', 'topic', 'label', 'tags'):
            m = re.search(r'\b' + k + r":\s*('(?:[^'\\]|\\.)*'|\[[^\]]*\])", obj)
            if m:
                kept.append((k, m.group(1)))
        src = src[:s0] + entry_js(entries[num], kept).lstrip() + src[s1:]
    DATA.write_text(src)


def main():
    want = [int(a) for a in sys.argv[1:]] or sorted(STORIES)
    write({n: build(n, STORIES[n]) for n in want})


if __name__ == '__main__':
    main()
