// Phase 1 visual QA for the project's Earth Engine image assets.
// Run this in the Earth Engine Code Editor with headscape-bengaluru selected.

var root = 'projects/headscape-bengaluru/assets/heatscape/';
var years = [1995, 2005, 2015, 2025];
var center = ee.Geometry.Point([77.5946, 12.9716]);

Map.setCenter(77.5946, 12.9716, 10);

var trueColor = {bands: ['red', 'green', 'blue'], min: 0.02, max: 0.30, gamma: 1.25};
var falseColor = {bands: ['nir', 'red', 'green'], min: 0.02, max: 0.38, gamma: 1.25};
var ndviVis = {
  min: -0.2,
  max: 0.8,
  palette: ['8c510a', 'd8b365', 'f6e8c3', 'c7eae5', '5ab4ac', '01665e']
};
var ndbiVis = {
  min: -0.5,
  max: 0.5,
  palette: ['2c7bb6', 'abd9e9', 'ffffbf', 'fdae61', 'd7191c']
};
var mndwiVis = {
  min: -0.5,
  max: 0.5,
  palette: ['8c510a', 'd8b365', 'f5f5f5', '80cdc1', '01665e']
};
var lstVis = {
  min: 20,
  max: 50,
  palette: ['313695', '74add1', 'ffffbf', 'fdae61', 'd73027']
};

years.forEach(function(year) {
  var composite = ee.Image(root + 'composite_' + year);
  var lst = ee.Image(root + 'lst_' + year);
  var visibleByDefault = year === 2025;

  print('Composite ' + year + ' bands', composite.bandNames());
  print('LST ' + year + ' bands', lst.bandNames());

  Map.addLayer(composite, trueColor, year + ' true colour (RGB)', visibleByDefault);
  Map.addLayer(composite, falseColor, year + ' false colour (NIR/R/G)', false);
  Map.addLayer(composite.select('ndvi'), ndviVis, year + ' NDVI', false);
  Map.addLayer(composite.select('ndbi'), ndbiVis, year + ' NDBI', false);
  Map.addLayer(composite.select('mndwi'), mndwiVis, year + ' MNDWI', false);
  Map.addLayer(lst.select('lst'), lstVis, year + ' Landsat LST (°C)', false);
});

var ancillary = root + 'ancillary/';
Map.addLayer(ee.Image(ancillary + 'dem'), {min: 700, max: 1000, palette: ['f7f7f7', '8c510a']}, 'DEM', false);
Map.addLayer(ee.Image(ancillary + 'slope'), {min: 0, max: 20, palette: ['ffffff', 'fdae61', 'd7191c']}, 'Slope', false);
Map.addLayer(ee.Image(ancillary + 'modis_lst_2025'), lstVis, 'MODIS LST 2025 (coarse)', false);

print('Visual checks: inspect cloud/gap patterns, vegetation around Cubbon Park/Lalbagh, water bodies, city-core NDBI, and LST holes.');
