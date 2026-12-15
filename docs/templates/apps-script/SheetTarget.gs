function openReleaseSpreadsheet_(source) {
  if (typeof RELEASE_TARGET === 'undefined') {
    throw new Error('Missing Apps Script release target.');
  }
  const { environment, scriptId, spreadsheetId } = RELEASE_TARGET;
  const properties = PropertiesService.getScriptProperties();
  if ((environment !== 'test' && environment !== 'production') ||
      !scriptId || scriptId !== ScriptApp.getScriptId() ||
      !spreadsheetId || properties.getProperty('APP_ENV') !== environment ||
      properties.getProperty('SPREADSHEET_ID') !== spreadsheetId) {
    throw new Error('Apps Script release target does not match runtime configuration.');
  }
  if (source && source.getId() !== spreadsheetId) {
    throw new Error('Spreadsheet event came from another file.');
  }
  return SpreadsheetApp.openById(spreadsheetId);
}

function verifyReleaseSpreadsheet() {
  openReleaseSpreadsheet_().getName();
  console.log('Configured spreadsheet is readable.');
}
