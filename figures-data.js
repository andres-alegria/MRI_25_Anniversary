/* ---------------------------------------------------------------------------
   MRI 25th Anniversary — cross-cutting figures
   ---------------------------------------------------------------------------
   The four infographics that sit alongside the 25 stories rather than inside
   them. In the report these are chapter-level figures, which is why they are
   not numbered on the mountain.

   Like stories-data.js, this file is NOT touched by a Claude Design export,
   so captions and titles survive a re-export.

   Add or remove entries freely — the section takes any number of figures.

     id        short slug, used only as a key
     title     label on the switcher rail; keep it short, it has to fit
     subtitle  the figure's title, one line above it while it is showing
     intro     optional: a few sentences under the title in the figure's full-screen
               view (figcards.js); any length, it wraps at 72ch
     introWidth optional: unused since the cards replaced the switcher (7 Dec 2026)
     src       path to the image, 16:9, relative to index.html
     alt       description for screen readers — say what the figure shows,
               not that it is a figure
     embed     instead of src/alt: the name of a live figure drawn by
               embeds.js ('timeline', 'observatories', 'hazards', 'glaciers')
     caption   sits under the figure; should tell a small story of its own
               rather than repeating the title. Leave empty for none.
--------------------------------------------------------------------------- */

// Order (MRI, 9 Dec 2026), following the IPCC logic: observations and monitoring, observed impacts,
// projected changes and risks, response. Adjust the order here.
const FIGURES = [
  {
    id: 'observatories',
    title: 'Observatories',
    subtitle: 'Observing the world’s mountains',
    intro: 'Each dot is a record of sustained monitoring in the world’s mountains — a weather station, stream gauge, glacier stake or vegetation plot. A coordinated network of observatories and interoperable data and information exchange allows us to monitor global changes in mountains comparable from range to range.',
    embed: 'observatories',
    caption: ''
  },
  {
    id: 'glaciers',
    title: 'Glaciers',
    subtitle: 'Glaciers in decline, icons of a changing cryosphere',
    intro: 'Within the last 50 years alone, the world’s glaciers lost more than 9 583 gigatonnes (Gt) of ice — equivalent to 26 mm of global sea-level rise. Most of that loss came after 2000. Since then, glaciers have lost about 5% of their ice worldwide, and up to 39% in some regions. A fast changing cryosphere compels actions on key issues such as hazards, water, and how new landscapes unveiling with glacier retreat are managed.',
    embed: 'glaciers',
    caption: ''
  },
  {
    id: 'populations',
    title: 'Populations & hazards',
    subtitle: 'Living with risk in the world’s mountains',
    intro: 'In 2015, 1.28 billion people lived in mountain regions. As the climate warms, the risks they face from exposure to hazards such as landslides, floods and changing water resources rise with it — fastest across Asia, the Andes and the African highlands, where mountain populations keep growing.',
    embed: 'hazards',
    caption: ''
  },
  {
    id: 'policy',
    title: 'Policy process',
    subtitle: 'Mountains in global policy through time',
    intro: 'Active engagement through policy processes ensures that mountains are prioritised and remain visible in addressing global change. Since the Alpine Convention of 1991, mountains have found a growing place in global environmental policy: 24 agreements have been written specifically for them, 10 in the past 25 years alone. Hover over a year to see what was agreed, or open the panels below the chart for the mountain-specific agreements by family.',
    embed: 'timeline',
    caption: ''
  }
];

/* Section heading — adjust wording here */
const FIGURES_EYEBROW = 'DATA VISUALISATIONS';
const FIGURES_HEADING = 'The bigger picture';
const FIGURES_STANDFIRST =
  'By integrating various forms of data and information, we can gain a comprehensive understanding of our changing mountains. These four select data visualisations represent themes that cut across our 25 stories — from the science, the policy, and the lived experiences and hopes they all carry.';

window.MRI_FIGURES = { FIGURES, FIGURES_EYEBROW, FIGURES_HEADING, FIGURES_STANDFIRST };
