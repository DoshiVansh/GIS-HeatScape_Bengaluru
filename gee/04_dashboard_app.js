// HeatScape Bengaluru Earth Engine App.
// Required table asset: projects/headscape-bengaluru/assets/heatscape/wards_hvi
// Raster assets: lulc_{1995,2005,2015,2025} and lst_{1995,2005,2015,2025}.
// LULC layers are deadline-fallback GHSL/index-rule maps, not validated RF maps.

var ASSET_ROOT = 'projects/headscape-bengaluru/assets/heatscape';
var YEARS = [1995, 2005, 2015, 2025];
var WARDS = ee.FeatureCollection(ASSET_ROOT + '/wards_hvi');
var LULC_PALETTE = ['d73027', '1a9850', 'fee08b', '4575b4', 'bdbdbd'];
var LST_VIS = {min: 22, max: 48, palette: ['313695', '74add1', 'ffffbf', 'f46d43', 'a50026']};
var DELTA_VIS = {min: -3.1, max: 0.5, palette: ['313695', '74add1', 'ffffbf', 'f46d43', 'a50026']};
var HVI_VIS = {min: 0, max: 1, palette: ['ffffcc', 'fd8d3c', '800026']};
// Uploaded by the owner at the project root (the upload dialog doesn't expose
// nested folders): projects/headscape-bengaluru/assets/scenario_ml_2035_gee.
var SCENARIO_ASSET = 'projects/headscape-bengaluru/assets/scenario_ml_2035_gee';
var COLORS = {
  ink: '#183247', muted: '#5c7082', accent: '#167d8d', accentDark: '#105d6a',
  page: '#f2f6f8', card: '#ffffff', line: '#dce5eb', soft: '#eaf4f5',
  warning: '#fff6df', warningInk: '#7a5712'
};

// Static summary copied from results/tables/ml_scenario_2035.csv. Historical
// land-cover transitions inform the 2035 scenario; the 2025 LST RF estimates
// the response. This is a land-cover what-if, not a climate forecast.
var scenarioTable = [
  [
    {label: 'Scenario', type: 'string'},
    {label: 'Modelled mean change (°C)', type: 'number'}
  ],
  ['2025 reference', 0.000],
  ['BAU 2035', -0.001819],
  ['Green 5%', -0.006793],
  ['Green 10%', -0.011529],
  ['Green 20%', -0.023093]
];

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

var layerSelect = ui.Select({
  items: ['LULC proxy', 'Land surface temperature', 'Ward HVI',
          '2035 ML scenario', '2035 modelled ΔLST'],
  value: 'LULC proxy',
  style: {stretch: 'horizontal', backgroundColor: '#f8fafb', border: '1px solid ' + COLORS.line,
          borderRadius: '8px', padding: '7px 9px', fontSize: '13px'}
});
var leftYear = ui.Select({items: YEARS.map(String), value: '1995',
                          style: {stretch: 'horizontal', borderRadius: '8px', fontSize: '13px'}});
var rightYear = ui.Select({items: YEARS.map(String), value: '2025',
                           style: {stretch: 'horizontal', borderRadius: '8px', fontSize: '13px'}});
var SCENARIO_CHOICES = ['BAU 2035', 'Green 5%', 'Green 10%', 'Green 20%'];
var leftScenario = ui.Select({items: SCENARIO_CHOICES, value: 'BAU 2035',
                              style: {stretch: 'horizontal', borderRadius: '8px', fontSize: '13px'}});
var rightScenario = ui.Select({items: SCENARIO_CHOICES, value: 'Green 20%',
                               style: {stretch: 'horizontal', borderRadius: '8px', fontSize: '13px'}});
var info = ui.Label('', {whiteSpace: 'pre-wrap', fontSize: '11px', color: COLORS.muted});
var chartPanel = ui.Panel({style: {stretch: 'horizontal'}});
var topWardsLabel = ui.Label('Loading ward ranking…',
                             {whiteSpace: 'pre-wrap', fontSize: '12px', color: COLORS.ink});
var scenarioChart = ui.Chart(scenarioTable).setChartType('LineChart').setOptions({
  title: '2035 modelled mean change vs 2025',
  width: 320,
  height: 225,
  colors: [COLORS.accent],
  lineWidth: 2,
  pointSize: 7,
  legend: {position: 'none'},
  hAxis: {title: 'Illustrative scenario', slantedText: true, slantedTextAngle: 20},
  vAxis: {title: 'Mean LST change (°C)', viewWindow: {min: -0.03, max: 0.005}},
  chartArea: {left: 65, top: 38, width: '68%', height: '54%'}
});

function swatch(color, label) {
  return ui.Panel({
    widgets: [
      ui.Label('', {backgroundColor: '#' + color, width: '18px', height: '14px',
                    borderRadius: '4px', margin: '2px 9px 2px 0'}),
      ui.Label(label, {fontSize: '12px', color: COLORS.ink, margin: '1px 0'})
    ],
    layout: ui.Panel.Layout.flow('horizontal'),
    style: {stretch: 'horizontal', margin: '2px 0'}
  });
}

var lulcLegend = ui.Panel({
  widgets: [
    swatch(LULC_PALETTE[0], 'Built-up'),
    swatch(LULC_PALETTE[1], 'Tree cover'),
    swatch(LULC_PALETTE[2], 'Crop / grass'),
    swatch(LULC_PALETTE[3], 'Water'),
    swatch(LULC_PALETTE[4], 'Barren / other')
  ],
  style: {shown: true, margin: '2px 0'}
});
var lstLegend = ui.Panel({
  widgets: [
    ui.Panel({
      widgets: LST_VIS.palette.map(function(color) {
        return ui.Label('', {backgroundColor: '#' + color, height: '12px',
                            borderRadius: '3px', stretch: 'horizontal'});
      }),
      layout: ui.Panel.Layout.flow('horizontal'),
      style: {stretch: 'horizontal'}
    }),
    ui.Panel({
      widgets: [
        ui.Label('Cooler · 22 °C', {fontSize: '10px', color: COLORS.muted,
                                  stretch: 'horizontal'}),
        ui.Label('Hotter · 48 °C', {fontSize: '10px', color: COLORS.muted,
                                   textAlign: 'right', stretch: 'horizontal'})
      ],
      layout: ui.Panel.Layout.flow('horizontal'),
      style: {stretch: 'horizontal', margin: '4px 0 0 0'}
    })
  ],
  style: {shown: false, margin: '4px 0'}
});
var hviLegend = ui.Panel({
  widgets: [
    ui.Panel({
      widgets: ['ffffcc', 'fd8d3c', '800026'].map(function(color) {
        return ui.Label('', {backgroundColor: '#' + color, height: '12px',
                            borderRadius: '3px', stretch: 'horizontal'});
      }),
      layout: ui.Panel.Layout.flow('horizontal'),
      style: {stretch: 'horizontal'}
    }),
    ui.Panel({
      widgets: [
        ui.Label('Lower · 0', {fontSize: '10px', color: COLORS.muted,
                              stretch: 'horizontal'}),
        ui.Label('Higher · 1', {fontSize: '10px', color: COLORS.muted,
                               textAlign: 'right', stretch: 'horizontal'})
      ],
      layout: ui.Panel.Layout.flow('horizontal'),
      style: {stretch: 'horizontal', margin: '4px 0 0 0'}
    })
  ],
  style: {shown: false, margin: '4px 0'}
});
var deltaLegend = ui.Panel({
  widgets: [
    ui.Panel({
      widgets: DELTA_VIS.palette.map(function(color) {
        return ui.Label('', {backgroundColor: '#' + color, height: '12px',
                            borderRadius: '3px', stretch: 'horizontal'});
      }),
      layout: ui.Panel.Layout.flow('horizontal'),
      style: {stretch: 'horizontal'}
    }),
    ui.Panel({
      widgets: [
        ui.Label('Cooler · −3.1 °C', {fontSize: '10px', color: COLORS.muted,
                                    stretch: 'horizontal'}),
        ui.Label('Warmer · +0.5 °C', {fontSize: '10px', color: COLORS.muted,
                                     textAlign: 'right', stretch: 'horizontal'})
      ],
      layout: ui.Panel.Layout.flow('horizontal'),
      style: {stretch: 'horizontal', margin: '4px 0 0 0'}
    })
  ],
  style: {shown: false, margin: '4px 0'}
});

function card(title, subtitle, widgets) {
  var contents = [ui.Label(title, {
    fontWeight: 'bold', fontSize: '13px', color: COLORS.ink,
    margin: '0 0 7px 0'
  })];
  if (subtitle) {
    contents.push(ui.Label(subtitle, {
      fontSize: '11px', color: COLORS.muted, whiteSpace: 'pre-wrap',
      margin: '0 0 8px 0'
    }));
  }
  widgets.forEach(function(widget) { contents.push(widget); });
  return ui.Panel({
    widgets: contents,
    layout: ui.Panel.Layout.flow('vertical'),
    style: {
      stretch: 'horizontal', backgroundColor: COLORS.card,
      border: '1px solid ' + COLORS.line, borderRadius: '12px',
      padding: '12px', margin: '0 0 10px 0'
    }
  });
}

function scenarioField(name) {
  if (name === 'Green 5%') return 'green5_c';
  if (name === 'Green 10%') return 'green10_c';
  if (name === 'Green 20%') return 'green20_c';
  return 'bau_c';
}

function scenarioDeltaField(name) {
  if (name === 'Green 5%') return 'd2035_g05';
  if (name === 'Green 10%') return 'd2035_g10';
  if (name === 'Green 20%') return 'd2035_g20';
  return 'd2035_bau';
}

function imageFor(kind, year, scenario) {
  if (kind === 'LULC proxy') {
    return ee.Image(ASSET_ROOT + '/lulc_' + year).select('lulc')
      .visualize({min: 1, max: 5, palette: LULC_PALETTE});
  }
  if (kind === 'Land surface temperature') {
    return ee.Image(ASSET_ROOT + '/lst_' + year).select('lst').visualize(LST_VIS);
  }
  if (kind === '2035 ML scenario' || kind === '2035 modelled ΔLST') {
    var deltaMode = kind === '2035 modelled ΔLST';
    var scenarioImage = ee.FeatureCollection(SCENARIO_ASSET)
      .reduceToImage([deltaMode ? scenarioDeltaField(scenario) : scenarioField(scenario)], ee.Reducer.first())
      .rename('lst');
    return scenarioImage.visualize(deltaMode ? DELTA_VIS : LST_VIS);
  }
  return ee.Image().float().paint(WARDS, 'hvi').visualize(HVI_VIS);
}

function refresh() {
  var kind = layerSelect.getValue();
  var yLeft = Number(leftYear.getValue());
  var yRight = Number(rightYear.getValue());
  var scenarioMode = kind === '2035 ML scenario' || kind === '2035 modelled ΔLST';
  var deltaMode = kind === '2035 modelled ΔLST';
  var scenarioLeft = leftScenario.getValue();
  var scenarioRight = rightScenario.getValue();
  leftMap.layers().reset([
    ui.Map.Layer(imageFor(kind, yLeft, scenarioLeft), {},
                 scenarioMode ? scenarioLeft : kind + ' ' + yLeft),
    ui.Map.Layer(WARDS.style({color: '555555', fillColor: '00000000', width: 1}), {}, 'Ward boundaries')
  ]);
  rightMap.layers().reset([
    ui.Map.Layer(imageFor(kind, yRight, scenarioRight), {},
                 scenarioMode ? scenarioRight : kind + ' ' + yRight),
    ui.Map.Layer(WARDS.style({color: '555555', fillColor: '00000000', width: 1}), {}, 'Ward boundaries')
  ]);
  compareRow.style().set('shown', !scenarioMode);
  scenarioCompareRow.style().set('shown', scenarioMode);
  lulcLegend.style().set('shown', kind === 'LULC proxy');
  lstLegend.style().set('shown', kind === 'Land surface temperature' || (scenarioMode && !deltaMode));
  deltaLegend.style().set('shown', deltaMode);
  hviLegend.style().set('shown', kind === 'Ward HVI');
  if (kind === 'LULC proxy') {
    info.setValue('GHSL / spectral-rule proxy classes. No independent accuracy assessment was completed.');
  } else if (kind === 'Land surface temperature') {
    info.setValue('Landsat surface skin temperature at satellite overpass; it is not air temperature.');
  } else if (deltaMode) {
    info.setValue('Modelled change from 2025 cell LST under the selected land-cover scenario. Blue indicates cooler modelled change; red indicates warmer. Fixed display scale: −3.1 to +0.5 °C; most cells change very little. Illustrative only; 2025 RF spatial-CV RMSE is 0.72 °C.');
  } else if (scenarioMode) {
    info.setValue('500 m ML estimates: 2025 observed LST plus the 2025 RF scenario change. 2035 land cover is estimated from 1995–2025 transitions. Future climate and weather are held fixed; illustrative only.');
  } else {
    info.setValue('Relative ward screening index, scaled 0–1; it is not a health-outcome measure.');
  }
}

var sidebar = ui.Panel({
  layout: ui.Panel.Layout.flow('vertical'),
  style: {
    width: '370px', minWidth: '340px', maxHeight: '100%',
    padding: '12px', backgroundColor: COLORS.page,
    border: '0px solid ' + COLORS.page
  }
});
var closeSidebar = ui.Button('Collapse', function() {
  sidebar.widgets().reset([openSidebar]);
  sidebar.style().set('width', '46px');
  sidebar.style().set('minWidth', '46px');
});
var openSidebar = ui.Button('☰', function() {
  sidebar.style().set('width', '370px');
  sidebar.style().set('minWidth', '340px');
  sidebar.widgets().reset(sidebarWidgets);
});
closeSidebar.style().set({
  backgroundColor: '#ffffff', color: '#17394d', border: '1px solid #9bb2bf',
  borderRadius: '8px', fontSize: '11px', padding: '7px 10px', margin: '0'
});
openSidebar.style().set({
  backgroundColor: COLORS.accent, color: '#ffffff', border: '0px solid ' + COLORS.accent,
  borderRadius: '9px', fontSize: '16px', padding: '10px', margin: '4px'
});
var brandText = ui.Panel({
  widgets: [
    ui.Label('HeatScape Bengaluru', {
      fontWeight: 'bold', fontSize: '18px', color: '#17394d', margin: '0 0 4px 0'
    }),
    ui.Label('Urban heat explorer · 1995—2025', {
      fontSize: '11px', color: '#526b7c', margin: '0'
    })
  ],
  layout: ui.Panel.Layout.flow('vertical'),
  style: {stretch: 'horizontal', backgroundColor: '#eaf4f5'}
});
var sidebarHeader = ui.Panel({
  widgets: [brandText, closeSidebar],
  layout: ui.Panel.Layout.flow('horizontal'),
  style: {
    stretch: 'horizontal', backgroundColor: '#eaf4f5',
    border: '1px solid #d4e4e8', borderRadius: '14px',
    padding: '14px 12px', margin: '0 0 10px 0'
  }
});
var compareRow = ui.Panel({
  widgets: [
    ui.Panel({
      widgets: [ui.Label('LEFT MAP', {fontSize: '10px', color: COLORS.muted,
                                    fontWeight: 'bold', margin: '0 0 4px 0'}), leftYear],
      layout: ui.Panel.Layout.flow('vertical'),
      style: {stretch: 'horizontal', margin: '0 7px 0 0'}
    }),
    ui.Panel({
      widgets: [ui.Label('RIGHT MAP', {fontSize: '10px', color: COLORS.muted,
                                     fontWeight: 'bold', margin: '0 0 4px 0'}), rightYear],
      layout: ui.Panel.Layout.flow('vertical'),
      style: {stretch: 'horizontal', margin: '0 0 0 7px'}
    })
  ],
  layout: ui.Panel.Layout.flow('horizontal'),
  style: {stretch: 'horizontal', margin: '8px 0 0 0'}
});
var scenarioCompareRow = ui.Panel({
  widgets: [
    ui.Panel({
      widgets: [ui.Label('LEFT SCENARIO', {fontSize: '10px', color: COLORS.muted,
                                         fontWeight: 'bold', margin: '0 0 4px 0'}), leftScenario],
      layout: ui.Panel.Layout.flow('vertical'),
      style: {stretch: 'horizontal', margin: '0 7px 0 0'}
    }),
    ui.Panel({
      widgets: [ui.Label('RIGHT SCENARIO', {fontSize: '10px', color: COLORS.muted,
                                          fontWeight: 'bold', margin: '0 0 4px 0'}), rightScenario],
      layout: ui.Panel.Layout.flow('vertical'),
      style: {stretch: 'horizontal', margin: '0 0 0 7px'}
    })
  ],
  layout: ui.Panel.Layout.flow('horizontal'),
  style: {stretch: 'horizontal', margin: '8px 0 0 0', shown: false}
});
var scenarioNote = ui.Label(
  'Green 20% changes about 5.99 km² of built cover to tree cover in the hottest, low-tree cells. Modelled mean change: −0.023 °C, much smaller than the RF 0.72 °C spatial-CV error. Chart axis is zoomed to make the small differences visible. Historical land-cover change informs the scenario; future weather and climate are not modelled. Illustrative only, not a physical forecast.',
  {fontSize: '11px', color: COLORS.ink, whiteSpace: 'pre-wrap', margin: '8px 0 0 0'}
);
var sidebarWidgets = [
  sidebarHeader,
  card('Compare map layers', 'Swipe between epochs. Choose the same layer on both sides.', [
    layerSelect, compareRow, scenarioCompareRow
  ]),
  card('Map legend', '', [lulcLegend, lstLegend, deltaLegend, hviLegend]),
  card('What you are viewing', '', [info]),
  card('2035 ML scenario · illustrative', 'The historical land-cover pattern estimates future built-up cells; the 2025 Random Forest estimates LST under each land-cover what-if.', [
    scenarioChart, scenarioNote
  ]),
  card('Explore a location', 'Click either map to see the four-epoch historical LST profile at that point.', [
    chartPanel
  ]),
  card('Highest HVI wards', 'Relative screening index; not a health-risk score.', [topWardsLabel])
];
sidebar.widgets().reset(sidebarWidgets);
rightMap.setControlVisibility(false);
leftMap.centerObject(WARDS, 10);
[layerSelect, leftYear, rightYear, leftScenario, rightScenario].forEach(function(widget) {
  widget.onChange(refresh);
});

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
                   width: 305, height: 210, colors: [COLORS.accent],
                   pointSize: 5, lineWidth: 2,
                   chartArea: {left: 48, top: 36, width: '76%', height: '65%'},
                   hAxis: {title: 'Epoch', format: '####'},
                   vAxis: {title: '°C'}, legend: {position: 'none'}});
    chartPanel.add(chart);
  });
});

WARDS.sort('hvi', false).limit(10).evaluate(function(result) {
  if (!result || !result.features) {
    topWardsLabel.setValue('Ward table is unavailable. Check that the wards_hvi asset is shared with App viewers.');
    return;
  }
  var names = result.features.map(function(feature, index) {
    var props = feature.properties;
    return (index + 1) + '. ' + props.ward_name + '  ·  ' + Number(props.hvi).toFixed(2);
  });
  topWardsLabel.setValue(names.join('\n'));
});

ui.root.clear();
ui.root.add(ui.Panel({
  widgets: [sidebar, mapComparison],
  layout: ui.Panel.Layout.flow('horizontal'),
  style: {stretch: 'both', backgroundColor: COLORS.page}
}));
refresh();
