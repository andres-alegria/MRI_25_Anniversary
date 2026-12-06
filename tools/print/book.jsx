/* ---------------------------------------------------------------------------
   MRI 25 print edition: the layout, run by InDesign.
   tools/print/make-print.py writes the content (DATA) and runs this file; it is
   not meant to be opened by hand. ExtendScript is ES3: no let, no arrow
   functions, no JSON, no Array.indexOf.

   Every type decision is a named paragraph or character style, every colour a
   named swatch, so the finished .indd can be restyled in InDesign itself.
   Geometry is in millimetres; type sizes are written in points ("9.4pt").
--------------------------------------------------------------------------- */
$.evalFile(File(DATA_FILE));

var LOG = [];
// every line goes to the log file at once, so a crash still leaves the trail up to it
var LOGFILE = File(DATA.out.log);
LOGFILE.encoding = 'UTF-8'; LOGFILE.lineFeed = 'Unix'; LOGFILE.open('w'); LOGFILE.close();
function log(s) {
  LOG.push(s);
  LOGFILE.open('a'); LOGFILE.writeln(s); LOGFILE.close();
}

// --- page, margins and grid: adjust here (keep TEXT_W/COL_W in make-print.py in step) -------
var G = {
  W: 210, H: 297, BLEED: 3,
  TOP: 18, BOTTOM: 22, IN: 20, OUT: 15, GUTTER: 5,      // text area 175 mm: two columns of 85
  CLIP_B: 118,          // bottom edge of the zoom clip on a story's first page (it bleeds off the top)
  CLIP_GAP: 8,          // space between the clip and the story's title
  FOLIO_Y: 281          // top of the footer line
};
var TEXT_W = G.W - G.IN - G.OUT;

// --- typefaces: adjust here ------------------------------------------------------------------
var SANS = 'Jost', SERIF = 'Source Serif 4';

var doc, PS = {}, CS = {}, SW = {}, MS = {};
var STYLE_NAMES = { 'Regular': ['Regular', 'Book', 'Roman'], 'Italic': ['Italic', 'It'], 'Medium': ['Medium'],
  'SemiBold': ['SemiBold', 'Semibold', 'Semi Bold'], 'Bold': ['Bold'] };

function face(fam, want) {
  var c = STYLE_NAMES[want] || [want];
  for (var i = 0; i < c.length; i++) if (app.fonts.itemByName(fam + '\t' + c[i]).isValid) return c[i];
  log('font missing: ' + fam + ' ' + want);
  return c[0];
}

function setp(obj, props) {
  for (var k in props) {
    try { obj[k] = props[k]; }
    catch (e) { log('set ' + (obj.name || obj.constructor.name) + '.' + k + ' = ' + props[k] + ': ' + e.message); }
  }
}

// ---------------------------------------------------------------------------------------------
function setup() {
  var dp = doc.documentPreferences;
  dp.facingPages = true;
  dp.pageWidth = G.W; dp.pageHeight = G.H;
  dp.documentBleedUniformSize = true;
  dp.documentBleedTopOffset = G.BLEED;
  var vp = doc.viewPreferences;
  vp.horizontalMeasurementUnits = MeasurementUnits.MILLIMETERS;
  vp.verticalMeasurementUnits = MeasurementUnits.MILLIMETERS;
  vp.rulerOrigin = RulerOrigin.PAGE_ORIGIN;
  doc.zeroPoint = [0, 0];
  setp(doc.marginPreferences, { top: G.TOP, bottom: G.BOTTOM, left: G.IN, right: G.OUT, columnCount: 2, columnGutter: G.GUTTER });
  app.pdfPlacePreferences.pdfCrop = PDFCrop.CROP_MEDIA;
  app.pdfPlacePreferences.transparentBackground = true;
}

function hex(h) { return [parseInt(h.substr(1, 2), 16), parseInt(h.substr(3, 2), 16), parseInt(h.substr(5, 2), 16)]; }
function swatch(nm, space, v) {
  var c = doc.colors.itemByName(nm);
  if (!c.isValid) c = doc.colors.add();
  setp(c, { name: nm, model: ColorModel.PROCESS, space: space, colorValue: v });
  return c;
}

function swatches() {
  SW.black = doc.swatches.itemByName('Black');
  SW.paper = doc.swatches.itemByName('Paper');
  SW.none = doc.swatches.itemByName('None');
  // adjust the palette here. MRI blue is Pantone 2935 C; the night colours match the plate's own sky
  SW.blue = swatch('MRI Blue', ColorSpace.CMYK, [100, 45, 0, 0]);
  SW.grey = swatch('Ink grey', ColorSpace.CMYK, [0, 0, 0, 68]);
  SW.rule = swatch('Hairline', ColorSpace.CMYK, [0, 0, 0, 30]);
  SW.frame = swatch('Frame', ColorSpace.RGB, hex('#f6f2e8'));
  SW.sky = swatch('Night sky', ColorSpace.RGB, hex('#12303F'));
  SW.nightText = swatch('Night text', ColorSpace.RGB, hex('#DCE8F1'));
  SW.nightDim = swatch('Night text dim', ColorSpace.RGB, hex('#93A9BC'));
  SW.nightAccent = swatch('Night accent', ColorSpace.RGB, hex('#4FA3D9'));
  SW.note = swatch('Production note', ColorSpace.CMYK, [0, 100, 0, 0]);
  for (var tg in DATA.tags) SW['Tag ' + tg] = swatch('Tag ' + tg, ColorSpace.RGB, hex(DATA.tags[tg]));
}

// a paragraph style: tab stops first, then the parent style, the font and the rest.
// (Tab stops set after the parent were refused with "Could not find text attribute" in
// InDesign 2026 once Body had a child, and the fast undo mode then rolled the style back.)
function ps(nm, base, fam, st, props, tabList) {
  var s = doc.paragraphStyles.itemByName(nm);
  if (!s.isValid) s = doc.paragraphStyles.add({ name: nm });
  if (tabList) tabs(s, tabList);
  if (base) s.basedOn = PS[base];
  if (fam) { try { s.appliedFont = fam; s.fontStyle = face(fam, st); } catch (e) { log('font ' + nm + ': ' + e.message); } }
  setp(s, props || {});
  PS[nm] = s;
  return s;
}
function cs(nm, props) {
  var s = doc.characterStyles.itemByName(nm);
  if (!s.isValid) s = doc.characterStyles.add({ name: nm });
  setp(s, props);
  CS[nm] = s;
  return s;
}
function tabs(style, list) {   // [[position mm, 'left'|'right'], ...]
  var t = [];
  for (var i = 0; i < list.length; i++)
    t.push({ position: list[i][0], alignment: list[i][1] == 'right' ? TabStopAlignment.RIGHT_ALIGN : TabStopAlignment.LEFT_ALIGN });
  try { style.tabList = t; } catch (e) { log('tabs ' + style.name + ': ' + e.message); }
  return style;
}
var SPAN = { spanColumnType: SpanColumnTypeOptions.SPAN_COLUMNS, spanSplitColumnCount: SpanColumnCountOptions.ALL };
function plus(a, b) { var o = {}, k; for (k in a) o[k] = a[k]; for (k in b) o[k] = b[k]; return o; }

function styles() {
  var COL = (TEXT_W - G.GUTTER) / 2;
  // --- story text: adjust sizes and spacing here
  ps('Body', null, SERIF, 'Regular', { pointSize: '9.4pt', leading: '13.6pt', firstLineIndent: 3.5, spaceBefore: 0, spaceAfter: 0,
    fillColor: SW.black, justification: Justification.LEFT_ALIGN, hyphenation: true, hyphenateCapitalizedWords: false,
    hyphenateLadderLimit: 2, hyphenateWordsLongerThan: 6, keepLinesTogether: true, keepFirstLines: 2, keepLastLines: 2 });
  ps('Body first', 'Body', null, null, { firstLineIndent: 0 });
  ps('Lead', 'Body first');                                     // set like the rest, as on the page; restyle here
  ps('Subhead', 'Body first', SANS, 'SemiBold', { pointSize: '10.5pt', leading: '13.5pt', spaceBefore: 4.2, spaceAfter: 1.4,
    keepWithNext: 2, hyphenation: false });
  ps('Quote', 'Body first', SERIF, 'Italic', { pointSize: '12pt', leading: '16.5pt', spaceBefore: 4, spaceAfter: 4, fillColor: SW.blue });
  ps('Note', 'Body first', SANS, 'Regular', { pointSize: '7.6pt', leading: '10.6pt', spaceAfter: 1.2, fillColor: SW.grey, hyphenation: false });
  ps('Note first', 'Note', null, null, { spaceBefore: 5, ruleAbove: true, ruleAboveLineWeight: '0.5pt', ruleAboveColor: SW.rule,
    ruleAboveOffset: '11pt', ruleAboveWidth: RuleWidth.COLUMN_WIDTH });
  ps('Figure', 'Body first', null, null, { pointSize: '2pt', leading: Leading.AUTO, autoLeading: 100, spaceBefore: 3.5, spaceAfter: 1.6,
    keepWithNext: 1, justification: Justification.CENTER_ALIGN, hyphenation: false, keepFirstLines: 1, keepLastLines: 1 });
  ps('Figure wide', 'Figure', null, null, plus(SPAN, { spanColumnMinSpaceBefore: 2, spanColumnMinSpaceAfter: 0 }));
  ps('Caption', 'Body first', SANS, 'Regular', { pointSize: '7.6pt', leading: '10.4pt', spaceAfter: 4.5, fillColor: SW.grey, hyphenation: false });
  ps('Caption wide', 'Caption', null, null, plus(SPAN, { spanColumnMinSpaceBefore: 0, spanColumnMinSpaceAfter: 5 }));
  ps('Refs head', 'Body first', SANS, 'SemiBold', { pointSize: '8.4pt', leading: '11pt', spaceBefore: 6, spaceAfter: 1.6, keepWithNext: 2,
    hyphenation: false, ruleAbove: true, ruleAboveLineWeight: '0.5pt', ruleAboveColor: SW.rule, ruleAboveOffset: '10pt', ruleAboveWidth: RuleWidth.COLUMN_WIDTH });
  ps('Ref', 'Body first', SANS, 'Regular', { pointSize: '7pt', leading: '9.6pt', leftIndent: 5, firstLineIndent: -5, spaceAfter: 0.8,
    fillColor: SW.grey, hyphenation: false }, [[5, 'left']]);
  ps('Ref plain', 'Ref', null, null, { leftIndent: 0, firstLineIndent: 0 });
  ps('Kicker', 'Body first', SANS, 'Medium', plus(SPAN, { pointSize: '7.6pt', leading: '10pt', tracking: 100, capitalization: Capitalization.ALL_CAPS,
    fillColor: SW.blue, spaceAfter: 2.2, hyphenation: false, keepWithNext: 3, spanColumnMinSpaceAfter: 0 }));
  ps('Story title', 'Body first', SANS, 'SemiBold', plus(SPAN, { pointSize: '24pt', leading: '28pt', spaceAfter: 2.4, hyphenation: false,
    balanceRaggedLines: true, keepWithNext: 2, spanColumnMinSpaceAfter: 0 }));
  ps('Authors', 'Body first', SANS, 'Regular', plus(SPAN, { pointSize: '8.8pt', leading: '12pt', fillColor: SW.grey, hyphenation: false,
    keepWithNext: 2, spanColumnMinSpaceAfter: 7 }));
  ps('Zone name', 'Body first', SANS, 'SemiBold', { pointSize: '8.4pt', leading: '10.4pt', spaceAfter: 0.6, hyphenation: false });
  ps('Zone range', 'Body first', SANS, 'Regular', { pointSize: '7.2pt', leading: '9.4pt', fillColor: SW.grey, hyphenation: false });

  // --- front, sections and back: adjust here
  ps('Eyebrow', 'Body first', SANS, 'Medium', { pointSize: '8pt', leading: '11pt', tracking: 220, capitalization: Capitalization.ALL_CAPS,
    fillColor: SW.blue, spaceAfter: 4, hyphenation: false });
  ps('Display title', 'Body first', SANS, 'Bold', { pointSize: '40pt', leading: '42pt', spaceAfter: 6, hyphenation: false, balanceRaggedLines: true });
  ps('Standfirst', 'Body first', SANS, 'Regular', { pointSize: '13pt', leading: '18.5pt', fillColor: SW.grey, hyphenation: false });
  ps('Section title', 'Body first', SANS, 'SemiBold', { pointSize: '26pt', leading: '30pt', spaceAfter: 3, hyphenation: false });
  ps('Section intro', 'Body first', SANS, 'Regular', { pointSize: '11.5pt', leading: '16pt', fillColor: SW.grey, hyphenation: false });
  ps('Figure title', 'Body first', SANS, 'SemiBold', { pointSize: '16pt', leading: '20pt', spaceAfter: 2.5, hyphenation: false });
  ps('Figure intro', 'Body first', SERIF, 'Regular', { pointSize: '10pt', leading: '14.6pt' });
  ps('Preamble head', 'Body first', SANS, 'SemiBold', { pointSize: '15pt', leading: '19pt', spaceAfter: 3, hyphenation: false });
  ps('Preamble', 'Body first', SERIF, 'Regular', { pointSize: '10.5pt', leading: '15.6pt', spaceAfter: 2.6 });
  ps('Signature', 'Body first', SANS, 'Regular', { pointSize: '9pt', leading: '12.5pt', spaceBefore: 3, fillColor: SW.grey });
  ps('TOC section', 'Body first', SANS, 'SemiBold', { pointSize: '9.4pt', leading: '12.5pt', spaceBefore: 3.6, hyphenation: false },
    [[COL, 'right']]);
  ps('TOC story', 'Body first', SANS, 'Regular', { pointSize: '9pt', leading: '12pt', leftIndent: 7, firstLineIndent: -7, spaceBefore: 1.8,
    rightIndent: 0, hyphenation: false, keepWithNext: 1 }, [[7, 'left'], [COL, 'right']]);
  ps('TOC authors', 'Body first', SANS, 'Regular', { pointSize: '7.6pt', leading: '10pt', leftIndent: 7, rightIndent: 8, fillColor: SW.grey, hyphenation: false });
  ps('Credits head', 'Body first', SANS, 'SemiBold', { pointSize: '8.4pt', leading: '11pt', spaceBefore: 3.4, keepWithNext: 1, hyphenation: false });
  ps('Credits', 'Body first', SANS, 'Regular', { pointSize: '8.4pt', leading: '11.6pt', hyphenation: false });
  ps('Credits list', 'Credits', null, null, { leftIndent: 6, firstLineIndent: -6, spaceAfter: 0.6 }, [[6, 'left']]);
  ps('Cover eyebrow', 'Eyebrow', null, null, { fillColor: SW.nightAccent });
  ps('Cover title', 'Display title', SANS, 'Bold', { pointSize: '44pt', leading: '46.5pt', fillColor: SW.paper });
  ps('Cover standfirst', 'Standfirst', null, null, { pointSize: '14pt', leading: '19.5pt', fillColor: SW.nightDim });
  ps('Back text', 'Body first', SANS, 'Regular', { pointSize: '10.5pt', leading: '15.5pt', fillColor: SW.nightText, hyphenation: false, spaceAfter: 4 });
  ps('Back small', 'Back text', null, null, { pointSize: '8pt', leading: '11pt', fillColor: SW.nightDim });
  ps('Folio', 'Body first', SANS, 'Medium', { pointSize: '7.5pt', leading: '9pt', hyphenation: false });
  ps('Running', 'Folio', SANS, 'Regular', { fillColor: SW.grey });
  ps('Production note', 'Body first', SANS, 'Medium', { pointSize: '9pt', leading: '12pt', fillColor: SW.note, hyphenation: false });

  cs('Italic', { fontStyle: 'Italic' });
  cs('Bold', { fontStyle: 'Bold' });
  cs('Superscript', { position: Position.SUPERSCRIPT });
  cs('Placeholder', { fillColor: SW.grey });
  for (var tg in DATA.tags) cs('Tag ' + tg, { fillColor: SW['Tag ' + tg] });
}

// ---------------------------------------------------------------------------------------------
function isLeft(p) { return p.side == PageSideOptions.LEFT_HAND; }
function area(p) { var l = isLeft(p) ? G.OUT : G.IN; return [G.TOP, l, G.H - G.BOTTOM, l + TEXT_W]; }
function bleed(p) { return [-G.BLEED, isLeft(p) ? -G.BLEED : 0, G.H + G.BLEED, isLeft(p) ? G.W : G.W + G.BLEED]; }
function lastOf(a) { return a[a.length - 1]; }

function addPage(master) {
  var p = doc.pages.add(LocationOptions.AT_END);
  p.appliedMaster = master;
  return p;
}
function frame(p, b, cols) {
  var tf = p.textFrames.add({ geometricBounds: b });
  tf.textFramePreferences.textColumnCount = cols || 1;
  tf.textFramePreferences.textColumnGutter = G.GUTTER;
  tf.textFramePreferences.insetSpacing = [0, 0, 0, 0];
  return tf;
}
function rect(p, b, fill) {
  var r = p.rectangles.add({ geometricBounds: b });
  r.strokeWeight = 0;
  r.fillColor = fill || SW.none;
  return r;
}
// place a file and fill the frame with it, centred (as the page's object-fit: cover)
function place(r, file, how) {
  var f = File(file);
  if (!f.exists) { log('missing file: ' + file); r.fillColor = SW.frame; return null; }
  try { r.place(f); }
  catch (e) { log('place ' + file + ': ' + e.message); r.fillColor = SW.frame; return null; }
  r.fit(how == 'fit' ? FitOptions.PROPORTIONALLY : FitOptions.FILL_PROPORTIONALLY);
  r.fit(FitOptions.CENTER_CONTENT);
  return r.allGraphics[0];
}

// text into a story: paragraphs joined, then their styles, then the character runs
function setText(st, paras) {
  var s = '', i, k;
  for (i = 0; i < paras.length; i++) s += paras[i].t + (i < paras.length - 1 ? '\r' : '');
  st.contents = s;
  if (st.paragraphs.length != paras.length) log('paragraph count ' + st.paragraphs.length + ' vs ' + paras.length + ' at "' + paras[0].t.substr(0, 40) + '"');
  var pos = 0;
  for (i = 0; i < paras.length; i++) {
    var P = paras[i];
    try { st.paragraphs[i].appliedParagraphStyle = PS[P.s]; } catch (e) { log('style ' + P.s + ': ' + e.message); }
    if (P.r) for (k = 0; k < P.r.length; k++) {
      try { st.characters.itemByRange(pos + P.r[k][0], pos + P.r[k][1] - 1).appliedCharacterStyle = CS[P.r[k][2]]; }
      catch (e) { log('run ' + P.r[k][2] + ': ' + e.message); }
    }
    pos += P.t.length + 1;
  }
}

function inlinePic(ip, f) {
  var r = ip.rectangles.add();
  r.geometricBounds = [0, 0, f.h, f.w];
  r.strokeWeight = 0;
  if (f.file) place(r, f.file, 'fill');
  else r.fillColor = SW.frame;                      // a picture still to come
  return r;
}

// a picture in place of the '#' that holds its paragraph: put it in first, then delete the '#',
// so a paragraph (or a table cell) never goes empty in between
function swapIn(par, fn) {
  fn(par.insertionPoints[0]);
  var ch = par.characters;
  for (var j = 0; j < ch.length; j++) if (ch[j].contents == '#') { ch[j].remove(); break; }
}

function inlineTable(ip, T) {
  var tb = ip.tables.add();
  tb.columnCount = T.cols.length;
  tb.bodyRowCount = T.rows.length;
  var c, r, k;
  for (c = 0; c < T.cols.length; c++) tb.columns[c].width = T.cols[c];
  setp(tb, { topBorderStrokeWeight: 0, bottomBorderStrokeWeight: 0, leftBorderStrokeWeight: 0, rightBorderStrokeWeight: 0 });
  var gal = T.kind == 'gallery';
  setp(tb.cells.everyItem(), { topEdgeStrokeWeight: 0, leftEdgeStrokeWeight: 0, rightEdgeStrokeWeight: 0,
    bottomEdgeStrokeWeight: gal ? 0 : '1.6pt', bottomEdgeStrokeColor: SW.paper,       // adjust: the white line between zones
    topInset: 0, bottomInset: gal ? 2.5 : 0, leftInset: gal ? 1.5 : 0, rightInset: gal ? 1.5 : 0 });
  for (r = 0; r < T.rows.length; r++) for (c = 0; c < T.cols.length; c++) {
    var cell = tb.rows[r].cells[c], paras = T.rows[r][c];
    setText(cell, paras);
    for (k = paras.length - 1; k >= 0; k--) if (paras[k].fig) {
      (function (fig) { swapIn(cell.paragraphs[k], function (at) { inlinePic(at, fig); }); })(paras[k].fig);
      // adjust the space around pictures inside tables here
      setp(cell.paragraphs[k], { spaceBefore: 0, spaceAfter: gal ? 1.2 : 0 });
    }
    if (!gal && c == 0) setp(cell, { fillColor: SW.frame, verticalJustification: VerticalJustification.CENTER_ALIGN,
      leftInset: 2.4, rightInset: 1.5, topInset: 1, bottomInset: 1 });
  }
  if (!gal) for (r = 0; r < T.rows.length - 1; r++) tb.rows[r].keepWithNextRow = true;   // the zones stay in one piece
  return tb;
}

// the pictures and tables of a story, last first so earlier paragraph numbers stay put
function figures(st, paras) {
  for (var i = paras.length - 1; i >= 0; i--) {
    var P = paras[i];
    if (!P.fig && !P.table) continue;
    try {
      (function (P) { swapIn(st.paragraphs[i], function (at) { if (P.fig) inlinePic(at, P.fig); else inlineTable(at, P.table); }); })(P);
    } catch (e) { log('figure in paragraph ' + i + ' after "' + (paras[i - 1] ? paras[i - 1].t.substr(0, 30) : '') + '": ' + e.message + ' line ' + e.line); }
  }
}

// add pages until the story fits
function flow(st, master) {
  var tf = lastOf(st.textContainers), n = 0;
  while (tf.overflows) {
    if (++n > 60) { log('flow stopped: 60 pages added for one story'); break; }
    var p = addPage(master);
    var nf = frame(p, area(p), 2);
    tf.nextTextFrame = nf;
    tf = nf;
  }
  return tf;
}
// drop pages a story no longer reaches
function trim(st) {
  var fr = st.textContainers;
  while (fr.length > 1 && lastOf(fr).characters.length == 0) {
    lastOf(fr).parentPage.remove();
    fr = st.textContainers;
  }
  lastOf(fr).textFramePreferences.verticalBalanceColumns = true;
}

function textBlock(p, b, paras, cols) {
  var tf = frame(p, b, cols);
  setText(tf.parentStory, paras);
  return tf;
}
// grow a frame to its text and return its bottom edge
function fitHeight(tf) {
  tf.textFramePreferences.autoSizingReferencePoint = AutoSizingReferenceEnum.TOP_CENTER_POINT;
  tf.textFramePreferences.autoSizingType = AutoSizingTypeEnum.HEIGHT_ONLY;
  return tf.geometricBounds[2];
}
function P(s, t) { return { s: s, t: t }; }

// ---------------------------------------------------------------------------------------------
function masters() {
  var A = doc.masterSpreads[0];
  A.namePrefix = 'A'; A.baseName = 'Text';
  var B = doc.masterSpreads.add(2); B.namePrefix = 'B'; B.baseName = 'Opener';
  var C = doc.masterSpreads.add(2); C.namePrefix = 'C'; C.baseName = 'Plain';
  MS.A = A; MS.B = B; MS.C = C;
  var all = [A, B, C], i, j;
  for (i = 0; i < all.length; i++) for (j = 0; j < all[i].pages.length; j++)
    setp(all[i].pages[j].marginPreferences, { top: G.TOP, bottom: G.BOTTOM, left: G.IN, right: G.OUT, columnCount: 2, columnGutter: G.GUTTER });

  // the running title: InDesign's own "Running Header" variable, pointed at the Story title style
  var tv = doc.textVariables.itemByName('Running Header');
  try {
    if (!tv.isValid) { tv = doc.textVariables.add(); tv.variableType = VariableTypes.MATCH_PARAGRAPH_STYLE_TYPE; }
    tv.variableOptions.appliedParagraphStyle = PS['Story title'];
    tv.variableOptions.searchStrategy = SearchStrategies.FIRST_ON_PAGE;
    tv.name = 'Story title';
  } catch (e) { log('running title variable: ' + e.message); tv = null; }

  // footer: page number on the outside edge; the book's title on left pages, the story's on right pages
  var y = [G.FOLIO_Y, 0, G.FOLIO_Y + 5, 0];
  for (i = 0; i < 2; i++) {
    var M = [A, B][i];
    var L = M.pages[0], R = M.pages[1];
    var f = L.textFrames.add({ geometricBounds: [y[0], G.OUT, y[2], G.OUT + 12] });
    f.insertionPoints[-1].contents = SpecialCharacters.AUTO_PAGE_NUMBER;
    f.paragraphs[0].appliedParagraphStyle = PS['Folio'];
    f = R.textFrames.add({ geometricBounds: [y[0], G.W - G.OUT - 12, y[2], G.W - G.OUT] });
    f.insertionPoints[-1].contents = SpecialCharacters.AUTO_PAGE_NUMBER;
    f.paragraphs[0].appliedParagraphStyle = PS['Folio'];
    f.paragraphs[0].justification = Justification.RIGHT_ALIGN;
    if (M == A) {
      f = L.textFrames.add({ geometricBounds: [y[0], G.OUT + 12, y[2], G.OUT + 120] });
      f.contents = DATA.hero.title;
      f.paragraphs[0].appliedParagraphStyle = PS['Running'];
      f = R.textFrames.add({ geometricBounds: [y[0], G.W - G.OUT - 150, y[2], G.W - G.OUT - 12] });
      if (tv) f.insertionPoints[-1].textVariableInstances.add({ associatedTextVariable: tv });
      f.paragraphs[0].appliedParagraphStyle = PS['Running'];
      f.paragraphs[0].justification = Justification.RIGHT_ALIGN;
    }
  }
}

// ---------------------------------------------------------------------------------------------
function cover() {
  var p = doc.pages[0];
  p.appliedMaster = MS.C;
  rect(p, [-G.BLEED, -G.BLEED, G.H + G.BLEED, G.W + G.BLEED], SW.sky);
  // The plate is wider than the page: its block runs edge to edge, the altitude scale falls off the
  // right, and its own sky continues the background. Adjust its size and position here.
  var W = 279, H = W / 1.5, x0 = -11, yb = G.H + G.BLEED;
  var r = rect(p, [yb - H, -G.BLEED, yb, G.W + G.BLEED]);
  var g = place(r, DATA.art.cover, 'fill');
  if (g) g.geometricBounds = [yb - H, x0, yb, x0 + W];
  var lg = rect(p, [14, G.IN - 5, 14 + 34 / 1.194, G.IN - 5 + 34]);   // the anniversary logo, white
  place(lg, DATA.art.logo_white, 'fit');
  // the title block: adjust its top edge and width here (it grows downwards with its text)
  fitHeight(textBlock(p, [54, G.IN - 5, 100, G.W - G.OUT - 20], [P('Cover eyebrow', DATA.hero.eyebrow), P('Cover title', DATA.hero.title),
    P('Cover standfirst', DATA.hero.standfirst)]));
}

function contentsPage() {
  var p = addPage(MS.C), a = area(p);
  textBlock(p, [a[0], a[1], a[0] + 16, a[3]], [P('Section title', 'Contents')]);
  return frame(p, [a[0] + 22, a[1], a[2], a[3]], 2);
}

function titlePage() {
  var p = addPage(MS.C), a = area(p);
  textBlock(p, [30, a[1], 128, a[3] - 20], [P('Eyebrow', DATA.hero.eyebrow), P('Display title', DATA.hero.title),
    P('Standfirst', DATA.hero.standfirst)]);
  var line = p.graphicLines.add({ geometricBounds: [140, a[1], 140, a[3]] });
  line.strokeWeight = '0.5pt'; line.strokeColor = SW.rule;
  textBlock(p, [148, a[1], a[2], a[1] + 125], DATA.preamble);          // half a page: adjust its width here
  return p;
}

function journeySpread() {
  var L = addPage(MS.C), R = addPage(MS.C);
  // the map across both pages; the block's left corner just inside the page, the altitude scale on the right
  var r = rect(L, [-G.BLEED, -G.BLEED, G.H + G.BLEED, 2 * G.W + G.BLEED]);
  var g = place(r, DATA.art.journey, 'fill');
  var H = G.H + 2 * G.BLEED, W = H * 1.5, x0 = -12;
  if (g) g.geometricBounds = [-G.BLEED, x0, G.H + G.BLEED, x0 + W];
  textBlock(L, [16, G.OUT, 60, 135], [P('Section title', DATA.journey.title), P('Section intro', DATA.journey.sub)]);
  return L;
}

function storyPages(S) {
  var p = addPage(MS.B), b = bleed(p), a = area(p);
  var clip = rect(p, [b[0], b[1], G.CLIP_B, b[3]]);
  place(clip, S.clip, 'fill');
  var tf = frame(p, [G.CLIP_B + G.CLIP_GAP, a[1], a[2], a[3]], 2);
  var st = tf.parentStory;
  setText(st, S.paras);
  flow(st, MS.A);
  figures(st, S.paras);
  flow(st, MS.A);
  trim(st);
  if (S.note) {                                    // a note for the designer, on the pasteboard: not printed
    var x = isLeft(p) ? -75 : G.W + 10;
    var n = textBlock(p, [20, x, 110, x + 60], [P('Production note', S.note)]);
    n.nonprinting = true;
    n.fillColor = SW.frame;
    n.textFramePreferences.insetSpacing = [3, 3, 3, 3];
  }
  S.page = p.name;
  log('stop ' + S.stop + ': pages ' + p.name + '-' + lastOf(st.textContainers).parentPage.name);
}

function biggerPicture() {
  var F = DATA.figures, items = F.items, i;
  var p = addPage(MS.B), a = area(p);
  var head = textBlock(p, [a[0], a[1], a[0] + 50, a[3]], [P('Eyebrow', F.eyebrow), P('Section title', F.heading), P('Section intro', F.standfirst)]);
  var y = fitHeight(head) + 12;
  F.page = p.name;
  for (i = 0; i < items.length; i++) {
    if (i) { p = addPage(MS.B); a = area(p); y = a[0]; }
    var it = items[i];
    var tb = textBlock(p, [y, a[1], y + 40, a[3]], [P('Eyebrow', it.kicker), P('Figure title', it.title), P('Figure intro', it.intro)]);
    var top = fitHeight(tb) + 7;
    var w = TEXT_W, h = w * it.h / it.w;
    if (top + h > a[2]) { h = a[2] - top; w = h * it.w / it.h; }     // too tall for what is left: scale down
    var r = rect(p, [top, a[1], top + h, a[1] + w]);
    place(r, it.file, 'fit');
    if (it.caption) textBlock(p, [top + h + 3, a[1], top + h + 20, a[3]], [P('Caption', it.caption)]);
    it.page = p.name;
  }
}

function aboutAndCredits() {
  var p = addPage(MS.B), a = area(p);
  var head = textBlock(p, [a[0], a[1], a[0] + 60, a[1] + 130], [P('Section title', 'About the Publication'), P('Section intro', DATA.about)]);
  var y = fitHeight(head) + 12;
  var t2 = textBlock(p, [y, a[1], y + 15, a[3]], [P('Section title', 'Credits')]);
  y = fitHeight(t2) + 4;
  var cr = frame(p, [y, a[1], a[2], a[3]], 2);
  setText(cr.parentStory, DATA.credits);
  flow(cr.parentStory, MS.B);
  DATA.aboutPage = p.name;
}

function backCover() {
  while ((doc.pages.length + 1) % 4 != 0) addPage(MS.C);        // a printed book has pages in fours
  var p = addPage(MS.C);
  rect(p, [-G.BLEED, -G.BLEED, G.H + G.BLEED, G.W], SW.sky);
  var lg = rect(p, [40, G.OUT + 5, 40 + 40 / 1.194, G.OUT + 45]);
  place(lg, DATA.art.logo_white, 'fit');
  textBlock(p, [120, G.OUT + 5, 230, G.W - G.IN - 25], [P('Back text', DATA.about)]);
  textBlock(p, [255, G.OUT + 5, 280, G.W - G.IN - 25], [P('Back small', DATA.url), P('Back small', 'ISBN [to come]   ·   ' + DATA.copyright)]);
}

function fillContents(tf) {
  var ps_ = [], i, S;
  ps_.push(P('TOC section', 'Preamble\t3'));
  ps_.push(P('TOC section', DATA.journey.title + '\t4'));
  for (i = 0; i < DATA.stories.length; i++) {
    S = DATA.stories[i];
    ps_.push(P('TOC story', S.stop + '\t' + S.title + '\t' + S.page));
    if (S.ready) {
      var by = S.paras[2].t.split('; '), names = [];
      for (var k = 0; k < by.length; k++) names.push(by[k].split(', ')[0]);
      ps_.push(P('TOC authors', names.join(', ')));
    }
  }
  ps_.push(P('TOC section', DATA.figures.heading + '\t' + DATA.figures.page));
  for (i = 0; i < DATA.figures.items.length; i++)
    ps_.push(P('TOC story', '\t' + DATA.figures.items[i].title + '\t' + DATA.figures.items[i].page));
  ps_.push(P('TOC section', 'About the Publication and credits\t' + DATA.aboutPage));
  setText(tf.parentStory, ps_);
  if (tf.overflows) log('contents do not fit on one page');
}

// ---------------------------------------------------------------------------------------------
function step(name, fn) {
  var t0 = new Date().getTime();
  log('start ' + name);
  try { fn(); log('ok ' + name + ' (' + Math.round((new Date().getTime() - t0) / 1000) + ' s)'); }
  catch (e) { log('FAILED ' + name + ': ' + e.message + ' (line ' + e.line + ')'); }
}

function main() {
  app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
  app.scriptPreferences.measurementUnit = MeasurementUnits.MILLIMETERS;
  app.scriptPreferences.enableRedraw = false;
  doc = app.documents.add(false);
  step('setup', setup);
  step('swatches', swatches);
  step('styles', styles);
  step('masters', masters);
  step('cover', cover);
  var toc;
  step('contents page', function () { toc = contentsPage(); });
  step('title page', titlePage);
  step('journey spread', journeySpread);
  for (var i = 0; i < DATA.stories.length; i++) (function (S) { step('stop ' + S.stop, function () { storyPages(S); }); })(DATA.stories[i]);
  step('bigger picture', biggerPicture);
  step('about and credits', aboutAndCredits);
  step('back cover', backCover);
  step('contents', function () { fillContents(toc); });
  step('save', function () { doc.save(File(DATA.out.indd)); });
  step('pdf', function () {
    var e = app.pdfExportPreferences;
    e.pageRange = PageRange.ALL_PAGES;
    e.exportReaderSpreads = false;
    e.useDocumentBleedWithPDF = false;
    doc.exportFile(ExportFormat.PDF_TYPE, File(DATA.out.pdf), false, app.pdfExportPresets.itemByName('[High Quality Print]'));
  });
  log('pages: ' + doc.pages.length);
  try { doc.close(SaveOptions.NO); } catch (e) { log('close: ' + e.message); }
  app.scriptPreferences.userInteractionLevel = UserInteractionLevels.INTERACT_WITH_ALL;
  app.scriptPreferences.enableRedraw = true;
}

// main() runs directly: inside doScript's fast undo mode InDesign 2026 crashed on master pages
main();
LOG.join('\n');
