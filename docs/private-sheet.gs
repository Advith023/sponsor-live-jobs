// Sponsor Scout by Advith Ashok (github.com/Advith023/sponsor-live-jobs). Copyright (c) 2026 Advith Ashok. All rights reserved. Not licensed for reuse; see LICENSE.
// Lets the control centre and the refresh read the form's responses without publishing the sheet.
// Paste into the sheet's Extensions > Apps Script. Setup steps: control centre, Feedback from visitors.
// The key is made and kept inside Google. Never write it, or the finished link, in this repository.

function makeLink() {
  const props = PropertiesService.getScriptProperties();
  const key = Utilities.getUuid() + Utilities.getUuid();  // run again at any time to cancel the old link
  props.setProperty("KEY", key);
  console.log("Add this to the end of your web app link:\n?key=" + key);
}

function doGet(e) {
  const key = PropertiesService.getScriptProperties().getProperty("KEY");
  if (!key || !e || !e.parameter || e.parameter.key !== key) return ContentService.createTextOutput("Not allowed");
  const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheets().find((s) => s.getFormUrl());  // the form's own tab
  if (!sheet) return ContentService.createTextOutput("No form responses tab found");
  const csv = sheet.getDataRange().getDisplayValues()
    .map((row) => row.map((c) => '"' + c.replace(/"/g, '""') + '"').join(",")).join("\n");
  return ContentService.createTextOutput(csv);
}
