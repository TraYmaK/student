"""Build the course report DOCX from the verified ParkFlow implementation."""

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


ROOT = Path(__file__).parent
ASSETS = ROOT / "report_assets"
OUTPUT = ROOT.parent / "report.docx"


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    tc_pr.append(shading)


def set_cell_text(cell, text: str, *, bold=False, size=10) -> None:
    cell.text = ""
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.space_before = Pt(0)
    for i, line in enumerate(text.split("\n")):
        if i:
            paragraph.add_run().add_break()
        run = paragraph.add_run(line)
        run.bold = bold
        run.font.name = "Times New Roman"
        run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        run.font.size = Pt(size)


def add_table(doc, headers, rows, widths=None, font_size=10):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for i, header in enumerate(headers):
        set_cell_text(table.rows[0].cells[i], header, bold=True, size=font_size)
        set_cell_shading(table.rows[0].cells[i], "DCE6F1")
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            set_cell_text(cells[i], str(value), size=font_size)
    if widths:
        for row in table.rows:
            for idx, width in enumerate(widths):
                row.cells[idx].width = Cm(width)
    doc.add_paragraph()
    return table


def add_page_field(paragraph):
    run = paragraph.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    separate = OxmlElement("w:fldChar")
    separate.set(qn("w:fldCharType"), "separate")
    display = OxmlElement("w:t")
    display.text = "2"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run._r.extend([begin, instr, separate, display, end])


def body(doc, text, *, first_line=True, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.first_line_indent = Cm(1.25) if first_line else Cm(0)
    p.add_run(text)
    return p


def heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run(text)
    run.bold = True
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    run.font.size = Pt(14)
    return p


def bullet(doc, text, numbered=False):
    p = doc.add_paragraph(style="List Number" if numbered else "List Bullet")
    p.paragraph_format.left_indent = Cm(1.25)
    p.paragraph_format.first_line_indent = Cm(-0.5)
    p.paragraph_format.line_spacing = 1.2
    p.paragraph_format.space_after = Pt(2)
    p.add_run(text)
    return p


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(7)
    p.paragraph_format.first_line_indent = Cm(0)
    run = p.add_run(text)
    run.font.size = Pt(11)
    return p


def image(doc, filename, label, width=15.3):
    path = ASSETS / filename
    if not path.exists():
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    p.add_run().add_picture(str(path), width=Cm(width))
    caption(doc, label)


def configure_document(doc):
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(3)
    section.right_margin = Cm(1.5)
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    section.different_first_page_header_footer = True

    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.font.size = Pt(14)
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_after = Pt(3)
    normal.paragraph_format.first_line_indent = Cm(1.25)

    for name in ("List Bullet", "List Number"):
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        style.font.size = Pt(14)

    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_field(footer)

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    header.paragraph_format.first_line_indent = Cm(0)
    run = header.add_run("ParkFlow — система бронирования парковочных мест")
    run.font.name = "Times New Roman"
    run.font.size = Pt(9)
    run.italic = True


def build():
    doc = Document()
    configure_document(doc)
    doc.core_properties.title = (
        "Отчёт по лабораторной работе № 2 — Система управления и бронирования парковочных мест"
    )
    doc.core_properties.subject = "Объектное моделирование интеллектуальных систем"
    doc.core_properties.author = "Сечейко Н. В."

    # Титульный лист, оформленный по примеру example.docx и отчётов SIMZIS.
    cover_lines = [
        "Министерство образования Республики Беларусь",
        "Учреждение образования",
        "«Белорусский государственный университет информатики и радиоэлектроники»",
        "ФАКУЛЬТЕТ ИНФОРМАЦИОННЫХ ТЕХНОЛОГИЙ И УПРАВЛЕНИЯ",
        "Кафедра интеллектуальных информационных технологий",
    ]
    for line in cover_lines:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(5)
        r = p.add_run(line)
        r.bold = True
        r.italic = True
        r.font.size = Pt(14)

    for _ in range(5):
        doc.add_paragraph()

    for line, size in [
        ("ОТЧЁТ", 18),
        ("по лабораторной работе № 2", 16),
        ("по дисциплине «Объектное моделирование интеллектуальных систем»", 14),
        ("«Система управления и бронирования парковочных мест»", 14),
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(8)
        r = p.add_run(line)
        r.bold = True
        r.italic = True
        r.font.size = Pt(size)

    for _ in range(4):
        doc.add_paragraph()
    for line in [
        "Выполнил",
        "ст. гр. 421702    Сечейко Н. В.",
        "Проверила    Е. Д. Кветко",
    ]:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p.paragraph_format.right_indent = Cm(1)
        p.paragraph_format.first_line_indent = Cm(0)
        p.paragraph_format.space_after = Pt(7)
        r = p.add_run(line)
        r.bold = True
        r.italic = True

    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Cm(0)
    r = p.add_run("Минск 2026")
    r.bold = True
    r.italic = True
    doc.add_page_break()

    heading(doc, "1 Цель и задание")
    body(
        doc,
        "Цель работы — реализовать веб-систему управления и бронирования парковочных "
        "мест в соответствии с исходным документом «Система управления и бронирования "
        "парковочных мест». Система должна автоматизировать поиск парковки, резервирование "
        "места на временной интервал, оплату, контроль въезда и выезда, мониторинг занятости "
        "и управление тарифами."
    )
    body(doc, "В рамках задания требовалось:")
    for text in [
        "реализовать раздельные рабочие пространства водителя, оператора парковки и системного администратора;",
        "обеспечить ведение пользователей, транспортных средств, парковок, зон и физических мест;",
        "реализовать расчёт тарифа, бронирование с 15-минутным удержанием, оплату, отмену и продление;",
        "предусмотреть электронный талон с QR-кодом и сценарии въезда/выезда по QR-коду или государственному номеру;",
        "учесть овертайм, зарядные сессии электромобилей, динамическое ценообразование и корпоративные пропуска;",
        "проверить основные сценарии автоматическими тестами и собрать клиентское приложение для production.",
    ]:
        bullet(doc, text, numbered=True)
    body(
        doc,
        "Исходным материалом является PDF-документ объёмом 20 страниц с описанием ролей, "
        "подсистем, пользовательских сценариев, UML/ER-диаграмм, макетов экранов и рекомендаций "
        "по реализации."
    )

    heading(doc, "2 Анализ предметной области")
    body(
        doc,
        "Парковочная платформа объединяет каталог парковок, расписание доступности мест, "
        "платёжный контур и подсистему контроля доступа. Бронь связывает пользователя, "
        "автомобиль, выбранное место и интервал времени. После оплаты бронь становится "
        "пропуском; при въезде она преобразуется в фактическую парковочную сессию."
    )
    heading(doc, "2.1 Роли и функции", 2)
    add_table(
        doc,
        ["Роль", "Основные действия"],
        [
            (
                "Неавторизованный посетитель",
                "Может просматривать парковки, тарифы, искать свободные места и изучать схему. "
                "Для оформления брони требуется вход или регистрация.",
            ),
            (
                "Водитель",
                "Регистрация и вход; управление профилем автомобилей; поиск парковки по адресу, "
                "времени и типу ТС; просмотр схемы мест и цены; бронирование и оплата; просмотр "
                "талона, активных сессий и истории; продление и отмена брони.",
            ),
            (
                "Оператор парковки",
                "Мониторинг свободных/занятых/зарезервированных мест; состояние въездных и выездных "
                "шлагбаумов; ручные команды; проверка въезда/выезда по номеру; переназначение места; "
                "регистрация нарушений.",
            ),
            (
                "Системный администратор",
                "Аналитика дохода и загрузки; настройка тарифов; управление учетными записями; "
                "просмотр транзакций; создание парковок, зон и мест; управление корпоративными "
                "контрактами; оформление возврата по спорному списанию.",
            ),
        ],
        widths=[3.2, 12.2],
    )
    heading(doc, "2.2 Основные сценарии", 2)
    body(
        doc,
        "Сценарий бронирования: водитель задаёт начало и конец стоянки, выбирает парковку "
        "и свободное место, указывает свой автомобиль и просматривает расчёт. Система временно "
        "удерживает место на 15 минут. После успешной оплаты создаётся QR-пропуск и фиксируется "
        "государственный номер для сценария ANPR."
    )
    body(
        doc,
        "Сценарий проезда: при въезде система ищет подтверждённую бронь по QR-коду или номеру, "
        "проверяет временное окно и создаёт открытую парковочную сессию. При выезде рассчитывается "
        "задолженность за превышение времени или зарядку. Если сумма к оплате положительна, "
        "выезд блокируется до её погашения."
    )

    heading(doc, "3 Архитектура и модель данных")
    heading(doc, "3.1 Технологический стек", 2)
    add_table(
        doc,
        ["Уровень", "Реализация"],
        [
            ("Клиент", "React 18, TypeScript, Vite, Tailwind CSS, React Router."),
            ("Сервер", "Python, FastAPI, Pydantic; REST API и WebSocket."),
            ("Доступ к данным", "SQLAlchemy ORM; SQLite по умолчанию, PostgreSQL через DATABASE_URL."),
            ("Аутентификация", "JWT-токен, проверка ролей, PBKDF2-SHA256 для паролей."),
            ("Развёртывание", "Docker Compose: PostgreSQL, Redis, FastAPI и nginx-контейнер."),
            ("Фоновые задачи", "Демонстрационный asyncio-воркер освобождает истёкшие удержания; Celery/Redis оставлены как production-направление."),
        ],
        widths=[4.2, 11.2],
    )
    heading(doc, "3.2 Сущности и связи", 2)
    body(
        doc,
        "Модель данных нормализована по предметным объектам. Пользователь владеет "
        "транспортными средствами и создаёт бронирования. Парковка состоит из зон, зона "
        "содержит физические места, а для парковки задан тариф. Бронь относится к одному "
        "месту, автомобилю и временному интервалу; фактическое использование отражается "
        "сущностью парковочной сессии. Платёжные записи связаны с бронью или сессией."
    )
    add_table(
        doc,
        ["Группа сущностей", "Назначение"],
        [
            ("User, Vehicle", "Учетная запись, роль, контактные данные и автомобильные номера."),
            ("ParkingLot, ParkingZone, ParkingSpot", "Парковки, этажи/зоны, тип и физический статус каждого места."),
            ("Tariff", "Почасовые ставки, минимум биллинга, овертайм, зарядка и параметры динамического тарифа."),
            ("Booking, ParkingSession", "Планируемый интервал и фактический въезд/выезд."),
            ("Payment, ChargingSession", "История списаний/возвратов и учёт электроэнергии."),
            ("CorporateContract, Gate, Violation", "Корпоративные допуски, оборудование КПП и журнал нарушений."),
        ],
        widths=[5.3, 10.1],
    )
    heading(doc, "3.3 Организация приложения", 2)
    body(
        doc,
        "Сервер разделён на HTTP-маршруты, сервисы бизнес-логики, репозитории и ORM-модели. "
        "Маршруты обрабатывают транспортный уровень и авторизацию, сервисы выполняют правила "
        "бронирования и расчёта, а репозитории инкапсулируют чтение и запись данных."
    )
    body(
        doc,
        "Клиент организован по страницам и общим компонентам: Login, Catalog, ParkingMap, "
        "Checkout, Ticket, Bookings, Profile, Operator и Admin. События бронирования и доступа "
        "передаются через WebSocket-канал /ws/parking/{lot_id}; API-клиент добавляет JWT к "
        "защищённым запросам."
    )
    body(
        doc,
        "Направление потока данных: пользовательский интерфейс → REST/WebSocket API → "
        "сервисный слой → репозиторий/SQLAlchemy → SQLite или PostgreSQL. Такая структура "
        "разделяет ответственность и позволяет заменять отдельные реализации хранения и тарифов."
    )
    heading(doc, "3.4 Соответствие классов UML и реализации", 2)
    body(
        doc,
        "Имена из диаграмм представлены в коде явными классами, UI-компонентами и адаптерами. "
        "ORM-сущности приложения преобразуются в UML-проекции данных через UMLDataMapper.",
    )
    add_table(
        doc,
        ["Класс в исходной модели", "Реализация"],
        [
            ("MainApp, AppInjector", "backend/app/main.py; backend/app/core/injector.py и UI-фабрика в frontend."),
            ("BookingUI, OperatorUI, UI_Authorization, UI_ParkingSearch, UI_ParkingMap, UI_BookingPayment, UI_ElectronicTicket, UI_OperatorPanel, UI_Administration", "React-компоненты экранов, соответствующих состояниям пользовательского интерфейса в исходной диаграмме."),
            ("BookingController, SpotService, PaymentService", "Сервисы backend/app/services/; прежние имена сохранены как совместимые aliases."),
            ("UserData, ParkingSpotData, BookingData, TariffData", "UML-проекции в backend/app/models/uml_data.py; отображение ORM выполняет UMLDataMapper."),
            ("ITariffStrategy, StandardTariffStrategy, DynamicTariffStrategy", "backend/app/strategies/tariff.py."),
            ("DynamicPricingInjector, OccupancySensorService, WeatherServiceAdapter", "Компоненты динамического тарифа; погодный адаптер принимает демо-условие из API."),
            ("ElectricParkingSpotData, ChargingSession", "EV-тип места, поля зарядного оборудования и модель зарядной сессии."),
            ("CorporateSubscriptionService, CorporateContractData, SubscriptionPassData", "Проверка корпоративного допуска, контракт и DTO корпоративного пропуска."),
        ],
        widths=[6.0, 9.4],
    )

    heading(doc, "4 Реализация функциональности")
    heading(doc, "4.1 Бронирование и платёж", 2)
    body(
        doc,
        "При создании брони проверяются принадлежность автомобиля пользователю, корректность "
        "интервала, наличие тарифа и отсутствие пересечения с действующим удержанием, бронью "
        "или активной сессией. Новая запись получает статус pending_payment и дату окончания "
        "удержания через 15 минут. Успешная демонстрационная оплата переводит бронь в confirmed, "
        "записывает сумму, создаёт случайный QR-токен и платёжную транзакцию."
    )
    body(
        doc,
        "Основные состояния жизненного цикла: pending_payment → confirmed → active → completed. "
        "Ветви отмены и истечения удержания переводят бронь в cancelled или expired. Оплаченная "
        "бронь при допустимой отмене создаёт отдельную транзакцию возврата."
    )
    heading(doc, "4.2 Расчёт тарифов", 2)
    body(
        doc,
        "Базовая стоимость определяется тарифом парковки, длительностью интервала, минимальным "
        "временем тарификации и коэффициентом конкретного места. В упрощённой форме:"
    )
    body(
        doc,
        "Стоимость базовая = ставка за час × max(длительность, минимальный биллинг) / 60 × коэффициент места.",
        first_line=False,
        align=WD_ALIGN_PARAGRAPH.CENTER,
    )
    body(
        doc,
        "Для парковок с динамической стратегией результат умножается на коэффициент, вычисляемый "
        "с учётом загрузки, часа пик и погодного условия. Стратегия тарифа реализована через "
        "интерфейс ITariffStrategy; базовый расчёт не зависит от того, включена ли динамика."
    )
    body(
        doc,
        "Овертайм рассчитывается по ставке превышения пропорционально минутам. Оплата зарядки "
        "рассчитывается как потреблённые кВт·ч, умноженные на цену одного кВт·ч. Величины "
        "округляются до двух знаков после запятой."
    )
    heading(doc, "4.3 Контроль доступа и парковочные сессии", 2)
    body(
        doc,
        "Доступ на въезд проверяется по QR-токену либо нормализованному госномеру. Для брони "
        "предусмотрен допуск в пределах 30 минут относительно начала интервала. Повторный въезд "
        "по уже активной брони отклоняется. После успешной проверки создаётся ParkingSession, "
        "меняется статус брони и места, а модель КПП фиксирует команду открытия."
    )
    body(
        doc,
        "На выезде открытая сессия находится по QR-коду или госномеру. Если существует долг "
        "по овертайму или зарядке, API возвращает payment_required и не закрывает сессию. "
        "После погашения задолженности сессия закрывается и место становится свободным."
    )
    heading(doc, "4.4 Направления развития", 2)
    add_table(
        doc,
        ["Направление", "Реализованная часть"],
        [
            ("Динамическое ценообразование", "Стратегия учитывает порог загрузки, часы пик и переданное погодное условие."),
            ("Зарядные станции", "Места EV, запуск/остановка ChargingSession, учёт кВт·ч и добавление стоимости в задолженность."),
            ("Корпоративные контракты", "Список разрешённых номеров, срок действия, квота одновременно открытых сессий и въезд без разовой брони."),
        ],
        widths=[4.2, 11.2],
    )

    heading(doc, "5 Проверка и результаты")
    body(
        doc,
        "Серверные проверки выполнялись pytest и FastAPI TestClient на изолированной временной "
        "базе SQLite с демонстрационными данными. Перед сдачей были повторно запущены весь набор "
        "тестов и production-сборка TypeScript/Vite."
    )
    add_table(
        doc,
        ["Проверяемый сценарий", "Результат"],
        [
            ("Гостевой поиск/просмотр карты и требование входа для брони", "Пройдено"),
            ("Health-check, вход, неверный пароль и роли", "Пройдено"),
            ("Создание брони → оплата → въезд → выезд", "Пройдено"),
            ("Конфликт повторного бронирования одного места", "Пройдено"),
            ("Отмена оплаченной брони и возврат", "Пройдено"),
            ("Истечение удержания и отказ в поздней оплате", "Пройдено"),
            ("Овертайм: блокировка выезда и погашение долга", "Пройдено"),
            ("EV: старт зарядки, расчёт кВт·ч и биллинг", "Пройдено"),
            ("Корпоративный въезд и запрет повторного въезда", "Пройдено"),
            ("Панель оператора, аналитика и запрет доступа водителю к admin API", "Пройдено"),
            ("Базовая/динамическая стратегии тарификации", "Пройдено"),
            ("Возврат по спорной оплате и запрет повторного возврата", "Пройдено"),
            ("Фиксация нарушения оператором, отображение в АРМ и закрытие", "Пройдено"),
        ],
        widths=[11.5, 3.9],
    )
    body(
        doc,
        "Итог автоматизированного прогона: 17 тестов пройдены. Команда npm run build завершилась "
        "успешно: TypeScript проверен, frontend собран в production-ресурсы. В браузере дополнительно "
        "проверены каталог, интерактивная карта, оформление брони, электронный талон, панель "
        "оператора и панель администратора."
    )

    heading(doc, "6 Ограничения демонстрационной реализации")
    for text in [
        "Эквайринг является имитацией: карточные реквизиты принимаются для демонстрации и не сохраняются.",
        "Камера ANPR, QR-считыватель, физические датчики и шлагбаумы не подключены к оборудованию; сценарии проезда и команды КПП моделируются API.",
        "SQLite используется для запуска без инфраструктуры; PostgreSQL поддерживается настройкой DATABASE_URL и Docker Compose.",
        "Просроченные удержания обрабатываются asyncio-воркером внутри backend-процесса. Redis присутствует в Compose как инфраструктурная заготовка, но Celery не включён.",
        "Геолокация зависит от разрешения браузера; для production необходимо настроить HTTPS, секрет JWT, промышленный эквайринг и протокол оборудования.",
    ]:
        bullet(doc, text)

    heading(doc, "7 Запуск и демонстрационные данные")
    body(doc, "Локальный запуск backend:")
    for line in [
        "cd backend",
        "python3 -m venv .venv",
        "source .venv/bin/activate",
        "pip install -r requirements.txt",
        "uvicorn app.main:app --reload --port 8000",
    ]:
        p = body(doc, line, first_line=False, align=WD_ALIGN_PARAGRAPH.LEFT)
        p.paragraph_format.left_indent = Cm(1)
        p.runs[0].font.name = "Courier New"
        p.runs[0].font.size = Pt(10)
    body(doc, "В другом терминале запускается frontend:")
    for line in [
        "cd frontend",
        "npm install",
        "npm run dev",
    ]:
        p = body(doc, line, first_line=False, align=WD_ALIGN_PARAGRAPH.LEFT)
        p.paragraph_format.left_indent = Cm(1)
        p.runs[0].font.name = "Courier New"
        p.runs[0].font.size = Pt(10)
    add_table(
        doc,
        ["Роль", "Учетная запись", "Пароль"],
        [
            ("Водитель", "driver@parkflow.by", "driver123"),
            ("Оператор", "operator@parkflow.by", "operator123"),
            ("Администратор", "admin@parkflow.by", "admin123"),
        ],
        widths=[3.1, 7.3, 3.0],
    )
    body(
        doc,
        "Для демонстрации бронирования используется тестовая карта 4111 1111 1111 1111, "
        "срок 12/29, CVV 123. Backend API и интерактивная документация доступны на "
        "http://127.0.0.1:8000/docs; frontend в режиме разработки — на "
        "http://127.0.0.1:5173."
    )

    heading(doc, "8 Заключение")
    body(
        doc,
        "В ходе лабораторной работы реализована система управления парковочными местами "
        "ParkFlow. Она включает ролевой веб-интерфейс, управление транспортом и парковочной "
        "инфраструктурой, поиск и бронирование с 15-минутным удержанием, демонстрационную "
        "оплату, электронный QR-талон, контроль доступа, расчёт овертайма, операторские "
        "инструменты и административную аналитику."
    )
    body(
        doc,
        "Реализованы три направления развития из исходного задания: динамическая стратегия "
        "тарифа, зарядные сессии электромобилей и корпоративные контракты. Расчёт тарифа "
        "расширяется через ITariffStrategy, а серверная архитектура разделена на API, сервисы, "
        "репозитории и модели."
    )
    body(
        doc,
        "Основные сценарии подтверждены 17 автоматическими тестами, сборка клиентской части "
        "прошла успешно. Для промышленной эксплуатации потребуется заменить имитацию оплаты "
        "и оборудования на реальные интеграции и вынести периодические задачи в отдельную "
        "очередь Celery/Redis."
    )

    doc.add_page_break()
    heading(doc, "Приложение А Интерфейс разработанной системы")
    body(
        doc,
        "Ниже приведены снимки проверенной версии приложения ParkFlow. Снимки получены "
        "в браузере при запуске frontend и backend с демонстрационными данными.",
        first_line=False,
    )
    image(doc, "00-login.png", "Рисунок А.1 — Экран авторизации и регистрации")
    image(doc, "01-catalog.png", "Рисунок А.2 — Каталог парковок и параметры поиска")
    image(doc, "02-map.png", "Рисунок А.3 — Схема парковки и статусы мест")
    image(doc, "03-bookings.png", "Рисунок А.4 — Список бронирований водителя")
    image(doc, "04-checkout.png", "Рисунок А.5 — Оформление брони и 15-минутное удержание")
    image(doc, "05-ticket.png", "Рисунок А.6 — Оплаченный электронный талон с QR-кодом")
    image(doc, "06-operator.png", "Рисунок А.7 — Панель оператора парковки")
    image(doc, "07-admin.png", "Рисунок А.8 — Административная панель")

    doc.save(OUTPUT)
    print(f"Created {OUTPUT}")


if __name__ == "__main__":
    build()
