import fs from "node:fs/promises";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const inputPath = "/Users/huyubo/Desktop/智勇/画板湿度检测/画板湿度检测采购清单.xlsx";
const outputDir = "/Users/huyubo/Desktop/智勇/画板湿度检测/report_work/bom-preview";
await fs.mkdir(outputDir, { recursive: true });

const input = await FileBlob.load(inputPath);
const workbook = await SpreadsheetFile.importXlsx(input);
const summary = await workbook.inspect({
  kind: "workbook,sheet,table",
  maxChars: 12000,
  tableMaxRows: 30,
  tableMaxCols: 12,
  tableMaxCellChars: 120,
});
console.log("=== SUMMARY ===");
console.log(summary.ndjson);

const sheets = await workbook.inspect({ kind: "sheet", include: "id,name", maxChars: 4000 });
console.log("=== SHEETS ===");
console.log(sheets.ndjson);

const firstSheet = workbook.worksheets.getItemAt(0);
const used = firstSheet.getUsedRange(true);
console.log("=== USED RANGE VALUES ===");
console.log(JSON.stringify(used.values));

const preview = await workbook.render({
  sheetName: firstSheet.name,
  autoCrop: "all",
  scale: 1.5,
  format: "png",
});
await fs.writeFile(
  `${outputDir}/sheet-1.png`,
  new Uint8Array(await preview.arrayBuffer()),
);
console.log(`PREVIEW=${outputDir}/sheet-1.png`);
