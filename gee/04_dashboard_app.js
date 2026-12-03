// HeatScape Bengaluru Earth Engine App (Phase 5 MVP).
// Required table asset: projects/headscape-bengaluru/assets/heatscape/wards_hvi
// Raster assets: lulc_{1995,2005,2015,2025} and lst_{1995,2005,2015,2025}.
// LULC layers are deadline-fallback GHSL/index-rule maps, not validated RF maps.

var ASSET_ROOT = 'projects/headscape-bengaluru/assets/heatscape';
var YEARS = [1995, 2005, 2015, 2025];
var WARDS = ee.FeatureCollection(ASSET_ROOT + '/wards_hvi');
var LULC_PALETTE = ['d73027', '1a9850', 'fee08b', '4575b4', 'bdbdbd'];
var LST_VIS = {min: 22, max: 48, palette: ['313695', '74add1', 'ffffbf', 'f46d43', 'a50026']};
var HVI_VIS = {min: 0, max: 1, palette: ['ffffcc', 'fd8d3c', '800026']};

var leftMap = ui.Map();
var rightMap = ui.Map();
ui.Map.Linker([leftMap, rightMap]);
var mapComparison = ui.SplitPanel({
  firstPanel: leftMap,
  secondPanel: rightMap,
  orientation: 'horizontal',
  wipe: true,
  style: {stretch: 'both'}
});

var layerSelect = ui.Select({items: ['LULC proxy', 'Land surface temperature', 'Ward HVI'], value: 'LULC proxy'});
var leftYear = ui.Select({items: YEARS.map(String), value: '1995'});
var rightYear = ui.Select({items: YEARS.map(String), value: '2025'});
var info = ui.Label('Choose a layer and years. Click the map for a four-epoch LST profile.',
                    {whiteSpace: 'pre-wrap'});
var chartPanel = ui.Panel();
var topWardsLabel = ui.Label('Loading ward ranking…', {whiteSpace: 'pre-wrap'});

function swatch(color, label) {
  return ui.Panel({
    widgets: [
      ui.Label('', {backgroundColor: '#' + color, padding: '8px', margin: '2px 7px 2px 0'}),
      ui.Label(label, {fontSize: '12px', margin: '2px 0'})
    ],
    layout: ui.Panel.Layout.flow('horizontal')
  });
}

var lulcLegend = ui.Panel({
  widgets: [
    ui.Label('Land-cover classes', {fontWeight: 'bold'}),
    swatch(LULC_PALETTE[0], 'Built-up'),
    swatch(LULC_PALETTE[1], 'Tree cover'),
    swatch(LULC_PALETTE[2], 'Crop / grass'),
    swatch(LULC_PALETTE[3], 'Water'),
    swatch(LULC_PALETTE[4], 'Barren / other')
  ],
  style: {shown: true, margin: '6px 0'}
});
var lstLegend = ui.Panel({
  widgets: [
    ui.Label('Land-surface temperature', {fontWeight: 'bold'}),
    ui.Panel({
      widgets: LST_VIS.palette.map(function(color) {
        return ui.Label('', {backgroundColor: '#' + color, padding: '8px', stretch: 'horizontal'});
      }),
      layout: ui.Panel.Layout.flow('horizontal'),
      style: {stretch: 'horizontal'}
    }),
    ui.Label('Cooler 22 °C                                      Hotter 48 °C',
             {fontSize: '11px', whiteSpace: 'nowrap'})
  ],
  style: {shown: false, margin: '6px 0'}
});
var hviLegend = ui.Panel({
  widgets: [
    ui.Label('Relative ward HVI', {fontWeight: 'bold'}),
    ui.Panel({
      widgets: ['ffffcc', 'fd8d3c', '800026'].map(function(color) {
        return ui.Label('', {backgroundColor: '#' + color, padding: '8px', stretch: 'horizontal'});
      }),
      layout: ui.Panel.Layout.flow('horizontal'),
      style: {stretch: 'horizontal'}
    }),
    ui.Label('Lower 0                                                   Higher 1',
             {fontSize: '11px', whiteSpace: 'nowrap'})
  ],
  style: {shown: false, margin: '6px 0'}
});

function imageFor(kind, year) {
  if (kind === 'LULC proxy') {
    return ee.Image(ASSET_ROOT + '/lulc_' + year).select('lulc')
      .visualize({min: 1, max: 5, palette: LULC_PALETTE});
  }
  if (kind === 'Land surface temperature') {
    return ee.Image(ASSET_ROOT + '/lst_' + year).select('lst').visualize(LST_VIS);
  }
  return ee.Image().float().paint(WARDS, 'hvi').visualize(HVI_VIS);
}

function refresh() {
  var kind = layerSelect.getValue();
  var yLeft = Number(leftYear.getValue());
  var yRight = Number(rightYear.getValue());
  leftMap.layers().reset([
    ui.Map.Layer(imageFor(kind, yLeft), {}, kind + ' ' + yLeft),
    ui.Map.Layer(WARDS.style({color: '555555', fillColor: '00000000', width: 1}), {}, 'Ward boundaries')
  ]);
  rightMap.layers().reset([
    ui.Map.Layer(imageFor(kind, yRight), {}, kind + ' ' + yRight),
    ui.Map.Layer(WARDS.style({color: '555555', fillColor: '00000000', width: 1}), {}, 'Ward boundaries')
  ]);
  lulcLegend.style().set('shown', kind === 'LULC proxy');
  lstLegend.style().set('shown', kind === 'Land surface temperature');
  hviLegend.style().set('shown', kind === 'Ward HVI');
  info.setValue(kind === 'LULC proxy'
    ? 'Proxy land cover: built, tree, crop/grass, water, barren. No independent accuracy assessment.'
    : 'Landsat surface skin temperature in °C; not air temperature. HVI is a relative index.');
}

var sidebar = ui.Panel({
  layout: ui.Panel.Layout.flow('vertical'),
  style: {width: '320px', minWidth: '290px', padding: '12px', backgroundColor: 'white'}
});
var sidebarHeader = ui.Panel({layout: ui.Panel.Layout.flow('horizontal'),
                              style: {stretch: 'horizontal', margin: '0 0 8px 0'}});
var sidebarTitle = ui.Label('HeatScape Bengaluru',
                             {fontWeight: 'bold', fontSize: '19px', stretch: 'horizontal'});
var closeSidebar = ui.Button('×', function() {
  sidebar.widgets().reset([openSidebar]);
  sidebar.style().set('width', '46px');
});
var openSidebar = ui.Button('☰', function() {
  sidebar.style().set('width', '320px');
  sidebar.widgets().reset(sidebarWidgets);
});
sidebarHeader.add(sidebarTitle);
sidebarHeader.add(closeSidebar);
var sidebarWidgets = [
  sidebarHeader,
  ui.Label('Urban heat, land cover, and ward vulnerability (1995–2025)',
           {whiteSpace: 'pre-wrap', fontSize: '13px'}),
  layerSelect,
  ui.Label('Compare years'),
  ui.Panel({widgets: [leftYear, rightYear], layout: ui.Panel.Layout.flow('horizontal')}),
  lulcLegend,
  lstLegend,
  hviLegend,
  info,
  chartPanel,
  ui.Label('Highest HVI wards', {fontWeight: 'bold', margin: '8px 0 2px 0'}),
  topWardsLabel
];
sidebar.widgets().reset(sidebarWidgets);
rightMap.setControlVisibility(false);
leftMap.centerObject(WARDS, 10);
[layerSelect, leftYear, rightYear].forEach(function(widget) { widget.onChange(refresh); });

leftMap.onClick(function(coords) {
  var point = ee.Geometry.Point([coords.lon, coords.lat]);
  var samples = ee.FeatureCollection(YEARS.map(function(year) {
    var value = ee.Image(ASSET_ROOT + '/lst_' + year).select('lst').reduceRegion({
      reducer: ee.Reducer.first(), geometry: point, scale: 30, maxPixels: 10000
    }).get('lst');
    return ee.Feature(null, {year: year, lst: value});
  })).filter(ee.Filter.notNull(['lst'])).sort('year');
  chartPanel.clear();
  chartPanel.add(ui.Label('Loading LST samples…'));
  samples.size().evaluate(function(count) {
    chartPanel.clear();
    if (!count) {
      chartPanel.add(ui.Label('No valid Landsat LST sample at this location. Try another map point.'));
      return;
    }
    var chart = ui.Chart.feature.byFeature(samples, 'year', ['lst'])
      .setChartType('LineChart')
      .setOptions({title: 'Landsat LST at clicked location (°C)',
                   hAxis: {title: 'Epoch'}, vAxis: {title: '°C'}, legend: {position: 'none'}});
    chartPanel.add(chart);
  });
});

WARDS.sort('hvi', false).limit(10).evaluate(function(result) {
  if (!result || !result.features) {
    topWardsLabel.setValue('Ward table is unavailable. Check that the wards_hvi asset is shared with App viewers.');
    return;
  }
  var names = result.features.map(function(feature) {
    var props = feature.properties;
    return props.ward_name + ' (HVI ' + Number(props.hvi).toFixed(2) + ')';
  });
  topWardsLabel.setValue(names.join('\n'));
});

ui.root.clear();
ui.root.add(ui.Panel({
  widgets: [sidebar, mapComparison],
  layout: ui.Panel.Layout.flow('horizontal'),
  style: {stretch: 'both'}
}));
refresh();
