import { InputTable, OutputTable } from "builtIn/Data";

const seen = new Set();
const categories = new Set(["TIME", "STAFF", "COMFORT", "PAY", "BAG", "INFO"]);
for (let i = 0; i < InputTable.RowCount; i++) {
    const id = InputTable.Get(i, "id");
    const code = InputTable.Get(i, "category");
    if (code === "NONE") continue;
    if (id == null || !categories.has(code)) {
        throw new Error("Проверьте код и номер в строке " + (i + 1));
    }
    const key = String(id) + "/" + code;
    if (seen.has(key)) continue;
    seen.add(key);
    OutputTable.Append();
    for (const field of ["id", "category", "problem", "text"]) {
        OutputTable.GetColumn(field).Set(InputTable.Get(i, field));
    }
}
