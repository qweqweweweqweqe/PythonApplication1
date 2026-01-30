import logging
import io
import pandas as pd
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove

logging.basicConfig(level=logging.INFO)

API_TOKEN = '8238488595:AAGNVTV5WLmuizugq-ByVlncBN7LvdzsUik'
bot = Bot(token=API_TOKEN)
dp = Dispatcher()

class ReportStates(StatesGroup):
    choosing_report = State()
    waiting_for_file = State()

def get_main_keyboard():
    buttons = [
        [KeyboardButton(text="📅 Расписание")],
        [KeyboardButton(text="📝 Темы занятий"), KeyboardButton(text="👤 Студенты (Риск)")],
        [KeyboardButton(text="🚶 Посещаемость"), KeyboardButton(text="📂 Проверка ДЗ")],
        [KeyboardButton(text="✍️ Сдача ДЗ")]
    ]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await message.answer("Выберите тип отчета, который хотите сформировать:", reply_markup=get_main_keyboard())
    await state.set_state(ReportStates.choosing_report)

@dp.message(ReportStates.choosing_report)
async def report_selected(message: types.Message, state: FSMContext):
    await state.update_data(report_type=message.text)
    await message.answer(f"Вы выбрали: {message.text}. Пожалуйста, загрузите .xlsx файл.", reply_markup=ReplyKeyboardRemove())
    await state.set_state(ReportStates.waiting_for_file)

@dp.message(ReportStates.waiting_for_file, F.document)
async def handle_document(message: types.Message, state: FSMContext):
    data = await state.get_data()
    report_type = data.get('report_type')
    
    file_id = message.document.file_id
    file = await bot.get_file(file_id)
    file_path = file.file_path
    file_bytes = await bot.download_file(file_path)
    
    try:
        df = pd.read_excel(io.BytesIO(file_bytes.read()))
        response = "Результат анализа:\n\n"

        if report_type == "📅 Расписание":
            res = df['Дисциплина'].value_counts()
            for subject, count in res.items():
                response += f"🔹 {subject}: {count} пар(ы)\n"

        elif report_type == "📝 Темы занятий":
            import re
            pattern = r"Урок № \d+\. Тема: .+"
            invalid_rows = df[~df['Тема'].astype(str).str.contains(pattern, regex=True, na=False)]
            if invalid_rows.empty:
                response += "✅ Все темы заполнены корректно!"
            else:
                response += "⚠️ Ошибки в формате тем:\n"
                for i, row in invalid_rows.iterrows():
                    response += f"- Строка {i+2}: {row['Тема']}\n"

        elif report_type == "👤 Студенты (Риск)":
            risk_group = df[(df['ДЗ'] == 1) & (df['Классная'] < 3)]
            if risk_group.empty:
                response += "Студентов с такими критериями не найдено."
            else:
                for _, row in risk_group.iterrows():
                    response += f"🔴 {row['Студент']} (ДЗ: {row['ДЗ']}, Класс: {row['Классная']})\n"

        elif report_type == "🚶 Посещаемость":
            attendance = df.groupby('Преподаватель')['Посещаемость'].mean()
            low_attendance = attendance[attendance < 0.4] 
            if low_attendance.empty:
                response += "У всех преподавателей посещаемость выше 40%."
            else:
                for teacher, val in low_attendance.items():
                    response += f"📉 {teacher}: {val*100:.1f}%\n"

        elif report_type == "📂 Проверка ДЗ":
            df['Процент'] = (df['Проверено'] / df['Получено']) * 100
            lazy_teachers = df[df['Процент'] < 70]
            if lazy_teachers.empty:
                response += "Все педагоги проверяют более 70% заданий."
            else:
                for _, row in lazy_teachers.iterrows():
                    response += f"⚠️ {row['Преподаватель']}: {row['Процент']:.1f}% проверено\n"

        elif report_type == "✍️ Сдача ДЗ":
            df['Процент'] = (df['Сдано'] / df['Выдано']) * 100
            lazy_students = df[df['Процент'] < 70]
            if lazy_students.empty:
                response += "Все студенты сдали более 70% ДЗ."
            else:
                for _, row in lazy_students.iterrows():
                    response += f"❗ {row['Студент']}: {row['Процент']:.1f}% сдано\n"

        await message.answer(response)
        
    except Exception as e:
        await message.answer(f"❌ Ошибка при обработке файла: {e}\nУбедитесь, что названия колонок в Excel соответствуют требованиям.")
    
    await state.set_state(ReportStates.choosing_report)
    await message.answer("Выберите следующий отчет:", reply_markup=get_main_keyboard())

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())


