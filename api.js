import { InputTable, OutputTable } from "builtIn/Data";
import { fetch, Headers, AbortController } from "builtIn/Fetch";

const names = {
    TIME: "Расписание", STAFF: "Поведение персонала",
    COMFORT: "Состояние салона", PAY: "Билеты и оплата",
    BAG: "Багаж", INFO: "Информирование", NONE: "Без жалоб"
};

async function analyze(id, text) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 120000);
    try {
        const response = await fetch("http://127.0.0.1:8058/analyze", {
            method: "POST",
            headers: new Headers({"Content-Type": "application/json; charset=utf-8"}),
            body: JSON.stringify({id, text}),
            signal: controller.signal,
            redirect: "error"
        });
        if (!response.ok) throw new Error("HTTP " + response.status);
        const row = await response.json();
        if (row.id !== id || row.status !== "ok" || !Array.isArray(row.labels) ||
            row.labels.some(code => !Object.prototype.hasOwnProperty.call(names, code) || code === "NONE")) {
            throw new Error("Некорректный ответ модели");
        }
        return row;
    } catch (e) {
        throw new Error("Отзыв " + id + ". Проверьте запуск server.py. " + e.message);
    } finally {
        clearTimeout(timer);
    }
}

(async () => {
    const ids = new Set();
    for (let i = 0; i < InputTable.RowCount; i++) {
        const id = InputTable.Get(i, "id");
        const text = InputTable.Get(i, "text");
        if (!(id > 0) || ids.has(id) || !text || !text.trim()) {
            throw new Error("Проверьте id и текст отзыва в строке " + (i + 1));
        }
        ids.add(id);
        const row = await analyze(id, text);
        for (const code of (row.labels.length ? row.labels : ["NONE"])) {
            OutputTable.Append();
            OutputTable.GetColumn("id").Set(id);
            OutputTable.GetColumn("category").Set(code);
            OutputTable.GetColumn("problem").Set(names[code]);
            OutputTable.GetColumn("text").Set(text);
            OutputTable.GetColumn("review").Set(row.review ? "Да" : "Нет");
        }
    }
})();
