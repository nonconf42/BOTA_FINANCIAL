# Bota для Railway: весь Bota в одном файле app.py
import os
from datetime import date

import anthropic
import gradio as gr

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
FILE = "/data/bota.csv"


def add_expense(category, amount):
    f = open(FILE, "a", encoding="utf-8")
    f.write(f"{date.today()},{category},{amount}\n")
    f.close()
    return f"Записано: {category}, {amount} тенге"


def load():
    try:
        f = open(FILE, "r", encoding="utf-8")
        lines = f.readlines()
        f.close()
    except FileNotFoundError:
        lines = []
    expenses = []
    for line in lines:
        parts = line.strip().split(",")
        expenses.append({"date": parts[0], "category": parts[1], "amount": int(parts[2])})
    return expenses


def purchases(date_from, date_to):
    start = date.fromisoformat(date_from)
    end = date.fromisoformat(date_to)
    lines = []
    total = 0
    for expense in load():
        day = date.fromisoformat(expense["date"])
        if day >= start and day <= end:
            lines.append(f"{expense['date']} {expense['category']} — {expense['amount']} тенге")
            total += expense["amount"]
    lines.append(f"всего {total} тенге")
    return "\n".join(lines)


def undo():
    expenses = load()
    if len(expenses) == 0:
        return "Удалять нечего."
    removed = expenses.pop()
    f = open(FILE, "w", encoding="utf-8")
    for expense in expenses:
        f.write(f"{expense['date']},{expense['category']},{expense['amount']}\n")
    f.close()
    return f"Удалено: {removed['category']}, {removed['amount']} тенге"


TOOLS = [
    {"name": "add_expense",
     "description": "Записать одну покупку с сегодняшней датой. Категории: coffee, cafe, taxi, groceries, fun, home, other.",
     "input_schema": {"type": "object",
                      "properties": {"category": {"type": "string"}, "amount": {"type": "integer"}},
                      "required": ["category", "amount"]}},
    {"name": "purchases",
     "description": "Покупки пользователя с date_from по date_to включительно и сколько всего потрачено. Даты ГГГГ-ММ-ДД.",
     "input_schema": {"type": "object",
                      "properties": {"date_from": {"type": "string"}, "date_to": {"type": "string"}},
                      "required": ["date_from", "date_to"]}},
    {"name": "undo",
     "description": "Удалить последнюю записанную покупку, другие удалить нельзя. Чтобы исправить последнюю покупку, сначала вызови undo, дождись результата и только потом запиши её заново.",
     "input_schema": {"type": "object", "properties": {}}},
]


def run_tool(name, data):
    if name == "add_expense":
        return add_expense(data["category"], data["amount"])
    if name == "purchases":
        return purchases(data["date_from"], data["date_to"])
    if name == "undo":
        return undo()
    return f"Нет функции {name}"


messages = []


def answer(text):
    if text.strip() == "":
        return "Напишите сообщение."
    system = "Ты Bota, помощник по личным тратам. Отвечай коротко по-русски, без Markdown."
    messages.append({"role": "user", "content": f"Сегодня {date.today()}. {text}"})
    while True:
        response = client.messages.create(model="claude-haiku-5-5", max_tokens=16000,
                                          system=system, tools=TOOLS, messages=messages)
        messages.append({"role": "assistant", "content": response.content})
        if response.stop_reason != "tool_use":
            break
        results = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"🐍 {block.name}({block.input})")
                try:
                    result = run_tool(block.name, block.input)
                except Exception as error:
                    result = f"Ошибка: {error}"
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": result})
        messages.append({"role": "user", "content": results})
    reply = response.content[-1].text
    return reply


def respond(message, history):
    if len(history) == 0:
        messages.clear()
    return answer(message)


gr.ChatInterface(respond).launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)),
                                 auth=("bota", os.environ["BOTA_PASSWORD"]), show_error=True)
