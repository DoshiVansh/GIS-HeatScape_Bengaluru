// Phase 3 visual QA. Run after the UTFVI Earth Engine exports complete.
// Select headscape-bengaluru in the Code Editor before running.

var root = 'projects/headscape-bengaluru/assets/heatscape/';
var year = 2025; // Change to 1995, 2005 or 2015 to inspect another epoch.
var center = [77.5946, 12.9716];

var lst = ee.Image(root + 'lst_' + year).select('lst');
var utfvi = ee.Image(root + 'utfvi_' + year).select('utfvi');
var proxyLulc = ee.Image(root + 'lulc_' + year).select('lulc');

var lstVis = {
  min: 20,
  max: 50,
  palette: ['313695', '74add1', 'ffffbf', 'fdae61', 'd73027']
};
var utfviVis = {
  min: -0.02,
  max: 0.02,
  palette: ['313695', '74add1', 'ffffbf', 'fdae61', 'd73027']
};
var lulcVis = {
  min: 1,
  max: 5,
  palette: ['d73027', '1a9850', 'fee08b', '4575b4', 'bdbdbd']
};

Map.setCenter(center[0], center[1], 10);
Map.addLayer(lst, lstVis, year + ' Landsat LST (°C)', true);
Map.addLayer(utfvi, utfviVis, year + ' UTFVI', false);
Map.addLayer(proxyLulc, lulcVis, year + ' provisional LULC', false);

print('Inspect ' + year + ': LST should have no broad unexplained holes; UTFVI should track warm/cool spatial patterns.');
print('LULC is a provisional GHSL/index-rule fallback, not a validated RF classification.');
