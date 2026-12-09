/* ---------------------------------------------------------------------------
   MRI 25th Anniversary — "About this publication" and its credits
   ---------------------------------------------------------------------------
   The text of the About section and of the Credits pop-up, word for word from
   MRI's "Webpage Credits.docx" (9 Dec 2026). about.js draws both. Like
   stories-data.js, this file is NOT touched by a Claude Design export.

     ABOUT_PARAGRAPHS  the section's text, one string per paragraph
     CREDITS_LINK      the words of the link under it that opens the pop-up
     CREDITS_TITLE     the pop-up's heading
     CREDITS           one entry per group, in the order shown:
                         h  its heading (sentence case, like the site's other headings)
                         p  its paragraphs; HTML is allowed, e.g. a link or <br>
--------------------------------------------------------------------------- */

const ABOUT_PARAGRAPHS = [
  'This publication is a celebration of 25 years of the Mountain Research Initiative, but above all, it is a celebration of the people and communities behind it.',
  'We extend our heartfelt thanks to the authors who have so generously shared their knowledge, experiences, and perspectives; to the peer reviewers who have contributed their time and expertise to enriching these stories; and to all those whose creativity, dedication, and support have helped bring this collection to life.',
  'These 25 stories offer just a small glimpse into the extraordinary breadth of knowledge, curiosity, and commitment that characterises the global mountain research community. To all those who have been part of the Mountain Research Initiative’s journey over the past quarter-century, thank you.',
  'We look forward to continuing this journey together.'
];

const CREDITS_LINK = 'Credits';            // adjust the link's words here
const CREDITS_TITLE = 'Credits';

const CREDITS = [
  {
    h: 'Concept & editorial development',
    p: [
      'Grace Goss-Durant (Editor-in-chief), Carolina Adler, Glenn Hunt, Alexandrine Massot.',
      'Jörg Balsiger, Mark Carey, Adrienne Grêt-Regamey, Margreth Keiler, Joyce Kimutai, Amina Maharjan, Rob Marchant, Shawn Marshall, Mariana Melnykovych, Ignacio Palomo, Nick Pepin, Christian Rixen, Maria Shahgedanova, Ahmed Shams, Theresa Tribaldos.'
    ]
  },
  {
    h: 'Design, illustration, and data visualisation',
    p: ['Andrés Alegría<br><a href="https://www.graphicsinscience.com" target="_blank" rel="noopener">www.graphicsinscience.com</a>']
  },
  {
    h: 'Publication authors',
    p: ['Nand Kishor Agrawal, Lukas U. Arenson, Pamela Bachmann-Vargas, Harald Bugmann, Mark Carey, Tzu-Hsin Karen Chen, Aida Cuní-Sanchez, Olivier Dangles, Inés Dussaillant, Álvaro G. Gutiérrez, Wilfried Haeberli, Christian Huggel, Glenn Hunt, S. Chonbenthung Kikon, Joyce Kimutai, Sofia Lana, Marc Landry, Amina Maharjan, Athong Makury, Rob Marchant, Carlo Marin, Shawn Marshall, Mariano Masiokas, Mariana Melnykovych, Martin Mergili, Amlan Mishra, Holly Moulton, Randy Muñoz, Mari Oiry Varacca, Ignacio Palomo, Pratima Pandey, Nick Pepin, Christian Rixen, Emmanuel Salim, Léa Sallenave, Wolfgang Schöner, Karen Seto, Maria Shahgedanova, Ahmed Shams, Supongnukshi, John Supuk, Paula Terán Ospina, Heidi Thalman, Theresa Tribaldos, Roda Verheyen, Noah Walker-Crawford, Lucy Waruingi, Sonja Wipf, Inés Yanac León, Yan Zhong, Samuel Zweifel.']
  },
  {
    h: 'Peer reviewers',
    p: ['Carolina Adler, Irasema Alcántara-Ayala, Jörg Balsiger, Mark Carey, Ritodhi Chakraborty, Nickolai Denisov, Claire Galloni D\'Istria, Adrienne Grêt-Regamey, Matthias Huss, Christian Kull, Steven Lawry, Carla Marchant, Rodica Nitu, Ignacio Palomo, Julio C. Postigo, Estelle Razanatsoa, Lina Rodriguez, Pasang Sherpa, Robert Steiger, Ana Stritih, Susan Thieme, Anaïs Zimmer.']
  },
  {
    h: 'Additional contributions',
    p: ['Eunsong Cho']
  },
  {
    h: 'Technical support',
    p: ['Bobby Kiertlamlert, artd.']
  },
  {
    h: 'Funding and institutional support',
    p: [
      'The MRI gratefully acknowledges the Swiss Academy of Sciences (SCNAT) for its core funding, and the Centre for Development and Environment (CDE) at the University of Bern for its institutional support as the MRI’s host.',
      'We also extend our sincere thanks to the Swiss Agency for Development and Cooperation (SDC), the swissuniversities Development and Cooperation Network (SUDAC), the Swiss State Secretariat for Education, Research, and Innovation (SERI), the European Commission Horizon Europe Programme, the Office of Foreign Affairs of the Principality of Liechtenstein, Future Earth, and other partners whose funding contributions and support has helped make the MRI’s Flagship and Community-Led Activities possible.'
    ]
  }
];

window.MRI_ABOUT = { ABOUT_PARAGRAPHS, CREDITS_LINK, CREDITS_TITLE, CREDITS };
