// ЛР №3, ПБЗ, вариант 24 — 10 шаблонов запросов.
// Атрибуты выбираются через вершины Attribute и дуги HAS_ATTRIBUTE.
// Выполнять запросы по одному; запрос 10 изменяет граф и запускается последним.

// 1. Документы, зарегистрированные 1 декабря 2026 года.
MATCH (d:Document)-[:HAS_ATTRIBUTE]->
      (registered:Attribute {key: 'registered', value: '2026-12-01'})
MATCH (d)-[:HAS_ATTRIBUTE]->(created:Attribute {key: 'created'})
MATCH (d)-[:HAS_ATTRIBUTE]->(title:Attribute {key: 'title'})
MATCH (d)-[:HAS_TYPE]->(:DocumentType)-[:HAS_ATTRIBUTE]->
      (typeName:Attribute {key: 'name'})
RETURN d.number AS Номер, title.value AS Название, typeName.value AS Тип,
       created.value AS Дата_создания, registered.value AS Дата_регистрации
ORDER BY d.number;

// 2. Поручения с истекшим сроком на 2 декабря 2026 года.
MATCH (d:Document)-[:HAS_TASK]->(t:Task)-[:ASSIGNED_TO]->(e:Employee)
MATCH (d)-[:HAS_ATTRIBUTE]->(docTitle:Attribute {key: 'title'})
MATCH (t)-[:HAS_ATTRIBUTE]->(taskTitle:Attribute {key: 'title'})
MATCH (t)-[:HAS_ATTRIBUTE]->(due:Attribute {key: 'dueDate'})
MATCH (t)-[:HAS_ATTRIBUTE]->(status:Attribute {key: 'status'})
MATCH (e)-[:HAS_ATTRIBUTE]->(surname:Attribute {key: 'surname'})
MATCH (e)-[:HAS_ATTRIBUTE]->(givenName:Attribute {key: 'name'})
WHERE status.value <> 'Выполнено' AND due.value < '2026-12-02'
RETURN d.number AS Документ, docTitle.value AS Название_документа,
       taskTitle.value AS Поручение, due.value AS Срок,
       surname.value + ' ' + givenName.value AS Исполнитель
ORDER BY due.value;

// 3. Уведомления о задачах со сроком в ближайшие 7 дней
// (с 3 по 9 декабря 2026 года включительно).
MATCH (d:Document)-[:HAS_TASK]->(t:Task)-[:ASSIGNED_TO]->(e:Employee)
MATCH (d)-[:HAS_ATTRIBUTE]->(docTitle:Attribute {key: 'title'})
MATCH (t)-[:HAS_ATTRIBUTE]->(taskTitle:Attribute {key: 'title'})
MATCH (t)-[:HAS_ATTRIBUTE]->(due:Attribute {key: 'dueDate'})
MATCH (t)-[:HAS_ATTRIBUTE]->(status:Attribute {key: 'status'})
MATCH (e)-[:HAS_ATTRIBUTE]->(surname:Attribute {key: 'surname'})
MATCH (e)-[:HAS_ATTRIBUTE]->(givenName:Attribute {key: 'name'})
MATCH (e)-[:HAS_ATTRIBUTE]->(position:Attribute {key: 'position'})
WHERE status.value <> 'Выполнено'
  AND due.value >= '2026-12-03' AND due.value <= '2026-12-09'
RETURN d.number AS Документ, docTitle.value AS Название_документа,
       taskTitle.value AS Поручение, due.value AS Срок,
       surname.value + ' ' + givenName.value AS Исполнитель,
       position.value AS Должность
ORDER BY due.value;

// 4. Задачи и исполнители по документу ИСХ-205.
MATCH (d:Document {number: 'ИСХ-205'})-[:HAS_TASK]->(t:Task)
MATCH (t)-[:ASSIGNED_TO]->(e:Employee)
MATCH (t)-[:HAS_ATTRIBUTE]->(taskTitle:Attribute {key: 'title'})
MATCH (t)-[:HAS_ATTRIBUTE]->(due:Attribute {key: 'dueDate'})
MATCH (t)-[:HAS_ATTRIBUTE]->(status:Attribute {key: 'status'})
MATCH (e)-[:HAS_ATTRIBUTE]->(surname:Attribute {key: 'surname'})
MATCH (e)-[:HAS_ATTRIBUTE]->(givenName:Attribute {key: 'name'})
MATCH (e)-[:HAS_ATTRIBUTE]->(patronymic:Attribute {key: 'patronymic'})
MATCH (e)-[:HAS_ATTRIBUTE]->(position:Attribute {key: 'position'})
RETURN d.number AS Документ, t.code AS Код_задачи,
       taskTitle.value AS Поручение, due.value AS Срок,
       status.value AS Статус,
       surname.value + ' ' + givenName.value + ' ' + patronymic.value AS Исполнитель,
       position.value AS Должность;

// 5. Входящая документация от ООО «Вектор».
MATCH (d:Document)-[:FROM_EXTERNAL]->(org:ExternalOrg {code: 'ORG-01'})
MATCH (org)-[:HAS_ATTRIBUTE]->(orgName:Attribute {key: 'name'})
MATCH (d)-[:HAS_TYPE]->(:DocumentType)-[:HAS_ATTRIBUTE]->
      (:Attribute {key: 'name', value: 'Входящий'})
MATCH (d)-[:HAS_ATTRIBUTE]->(title:Attribute {key: 'title'})
MATCH (d)-[:HAS_ATTRIBUTE]->(registered:Attribute {key: 'registered'})
RETURN d.number AS Документ, title.value AS Название,
       orgName.value AS Корреспондент, registered.value AS Дата_регистрации
ORDER BY registered.value;

// 6. Внутренние документы, сформированные Общим отделом.
MATCH (d:Document)-[:FROM_DEPARTMENT]->(dep:Department {code: 'D-GEN'})
MATCH (dep)-[:HAS_ATTRIBUTE]->(depName:Attribute {key: 'name'})
MATCH (d)-[:HAS_TYPE]->(:DocumentType)-[:HAS_ATTRIBUTE]->
      (:Attribute {key: 'name', value: 'Внутренний'})
MATCH (d)-[:CREATED_BY]->(creator:Employee)
MATCH (creator)-[:HAS_ATTRIBUTE]->(creatorSurname:Attribute {key: 'surname'})
MATCH (creator)-[:HAS_ATTRIBUTE]->(creatorName:Attribute {key: 'name'})
MATCH (d)-[:HAS_ATTRIBUTE]->(title:Attribute {key: 'title'})
MATCH (d)-[:HAS_ATTRIBUTE]->(registered:Attribute {key: 'registered'})
RETURN d.number AS Документ, title.value AS Название,
       depName.value AS Подразделение,
       creatorSurname.value + ' ' + creatorName.value AS Автор,
       registered.value AS Дата_регистрации
ORDER BY registered.value;

// 7. Документы, находящиеся на контроле у Марии Кузнецовой.
MATCH (d:Document)-[:CONTROLLED_BY]->(e:Employee {id: 'E04'})
MATCH (e)-[:HAS_ATTRIBUTE]->(surname:Attribute {key: 'surname'})
MATCH (e)-[:HAS_ATTRIBUTE]->(givenName:Attribute {key: 'name'})
MATCH (d)-[:HAS_ATTRIBUTE]->(title:Attribute {key: 'title'})
MATCH (d)-[:HAS_ATTRIBUTE]->(registered:Attribute {key: 'registered'})
RETURN d.number AS Документ, title.value AS Название,
       surname.value + ' ' + givenName.value AS Контролер,
       registered.value AS Дата_регистрации
ORDER BY registered.value, d.number;

// 8. Карточка документа: резолюции и их авторы (для ВХ-118).
MATCH (d:Document {number: 'ВХ-118'})-[:HAS_RESOLUTION]->(r:Resolution)
MATCH (r)-[:WRITTEN_BY]->(e:Employee)
MATCH (d)-[:HAS_ATTRIBUTE]->(title:Attribute {key: 'title'})
MATCH (r)-[:HAS_ATTRIBUTE]->(resolutionText:Attribute {key: 'text'})
MATCH (e)-[:HAS_ATTRIBUTE]->(surname:Attribute {key: 'surname'})
MATCH (e)-[:HAS_ATTRIBUTE]->(givenName:Attribute {key: 'name'})
MATCH (e)-[:HAS_ATTRIBUTE]->(patronymic:Attribute {key: 'patronymic'})
MATCH (e)-[:HAS_ATTRIBUTE]->(position:Attribute {key: 'position'})
RETURN d.number AS Документ, title.value AS Название,
       resolutionText.value AS Резолюция,
       surname.value + ' ' + givenName.value + ' ' + patronymic.value AS Автор_резолюции,
       position.value AS Должность;

// 9. История переноса срока исполнения поручения T-004.
MATCH (t:Task {code: 'T-004'})-[:HAS_DEADLINE_CHANGE]->(c:DeadlineChange)
MATCH (d:Document)-[:HAS_TASK]->(t)
MATCH (t)-[:HAS_ATTRIBUTE]->(taskTitle:Attribute {key: 'title'})
MATCH (c)-[:HAS_ATTRIBUTE]->(oldDate:Attribute {key: 'oldDate'})
MATCH (c)-[:HAS_ATTRIBUTE]->(newDate:Attribute {key: 'newDate'})
MATCH (c)-[:HAS_ATTRIBUTE]->(changedOn:Attribute {key: 'changedOn'})
MATCH (c)-[:HAS_ATTRIBUTE]->(reason:Attribute {key: 'reason'})
RETURN d.number AS Документ, taskTitle.value AS Поручение,
       oldDate.value AS Прежний_срок, newDate.value AS Новый_срок,
       changedOn.value AS Дата_изменения, reason.value AS Причина;

// 10. Назначение нового исполнителя поручения T-003.
// Одноразовая операция: заменить E05 на E02, сохранив прежнего исполнителя.
MATCH (t:Task {code: 'T-003'})-[old:ASSIGNED_TO]->(previous:Employee)
MATCH (new:Employee {id: 'E02'})
MATCH (t)-[:HAS_ATTRIBUTE]->(taskTitle:Attribute {key: 'title'})
MATCH (previous)-[:HAS_ATTRIBUTE]->(previousSurname:Attribute {key: 'surname'})
MATCH (previous)-[:HAS_ATTRIBUTE]->(previousName:Attribute {key: 'name'})
MATCH (new)-[:HAS_ATTRIBUTE]->(newSurname:Attribute {key: 'surname'})
MATCH (new)-[:HAS_ATTRIBUTE]->(newName:Attribute {key: 'name'})
MERGE (t)-[:PREVIOUSLY_ASSIGNED_TO {changedOn: '2026-12-02'}]->(previous)
DELETE old
CREATE (t)-[:ASSIGNED_TO]->(new)
RETURN t.code AS Код_задачи, taskTitle.value AS Поручение,
       previousSurname.value + ' ' + previousName.value AS Прежний_исполнитель,
       newSurname.value + ' ' + newName.value AS Новый_исполнитель;
