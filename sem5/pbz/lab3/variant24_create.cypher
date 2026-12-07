// ЛР №3, ПБЗ, вариант 24 — «Делопроизводство».
// Значения предметных атрибутов вынесены в вершины Attribute и соединены
// с сущностями дугами HAS_ATTRIBUTE — по рекомендации методички.
// Даты ISO-формата хранятся как строки для совместимости версий Neo4j.

// Сущности и идентификаторы
MERGE (:Department {code: 'D-GEN'});
MERGE (:Department {code: 'D-HR'});
MERGE (:Department {code: 'D-LEGAL'});

MERGE (:Employee {id: 'E01'});
MERGE (:Employee {id: 'E02'});
MERGE (:Employee {id: 'E03'});
MERGE (:Employee {id: 'E04'});
MERGE (:Employee {id: 'E05'});

MERGE (:ExternalOrg {code: 'ORG-01'});
MERGE (:ExternalOrg {code: 'ORG-02'});
MERGE (:DocumentType {code: 'DT-IN'});
MERGE (:DocumentType {code: 'DT-OUT'});
MERGE (:DocumentType {code: 'DT-INTERNAL'});

MERGE (:Document {number: 'ВХ-101'});
MERGE (:Document {number: 'ИСХ-205'});
MERGE (:Document {number: 'ВН-033'});
MERGE (:Document {number: 'ВХ-118'});
MERGE (:Document {number: 'ИСХ-212'});
MERGE (:Document {number: 'ВН-034'});

MERGE (:Task {code: 'T-001'});
MERGE (:Task {code: 'T-002'});
MERGE (:Task {code: 'T-003'});
MERGE (:Task {code: 'T-004'});
MERGE (:Task {code: 'T-005'});
MERGE (:Task {code: 'T-006'});

MERGE (:Resolution {id: 'R-001'});
MERGE (:Resolution {id: 'R-002'});
MERGE (:DeadlineChange {id: 'DC-001'});

// Атрибуты подразделений, корреспондентов и типов документов
MATCH (n:Department {code: 'D-GEN'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Общий отдел'});
MATCH (n:Department {code: 'D-HR'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Отдел кадров'});
MATCH (n:Department {code: 'D-LEGAL'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Юридический отдел'});

MATCH (n:ExternalOrg {code: 'ORG-01'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'ООО «Вектор»'});
MATCH (n:ExternalOrg {code: 'ORG-02'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'АО «Техносервис»'});

MATCH (n:DocumentType {code: 'DT-IN'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Входящий'});
MATCH (n:DocumentType {code: 'DT-OUT'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Исходящий'});
MATCH (n:DocumentType {code: 'DT-INTERNAL'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Внутренний'});

// Атрибуты сотрудников
MATCH (n:Employee {id: 'E01'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'surname', value: 'Иванов'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Сергей'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'patronymic', value: 'Петрович'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'position', value: 'Специалист общего отдела'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'phone', value: '+7-900-100-01-01'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'email', value: 'ivanov@example.org'});

MATCH (n:Employee {id: 'E02'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'surname', value: 'Петрова'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Анна'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'patronymic', value: 'Игоревна'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'position', value: 'Главный специалист общего отдела'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'phone', value: '+7-900-100-01-02'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'email', value: 'petrova@example.org'});

MATCH (n:Employee {id: 'E03'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'surname', value: 'Сидоров'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Павел'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'patronymic', value: 'Олегович'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'position', value: 'Юрисконсульт'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'phone', value: '+7-900-100-01-03'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'email', value: 'sidorov@example.org'});

MATCH (n:Employee {id: 'E04'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'surname', value: 'Кузнецова'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Мария'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'patronymic', value: 'Викторовна'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'position', value: 'Начальник общего отдела'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'phone', value: '+7-900-100-01-04'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'email', value: 'kuznetsova@example.org'});

MATCH (n:Employee {id: 'E05'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'surname', value: 'Орлова'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'name', value: 'Елена'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'patronymic', value: 'Сергеевна'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'position', value: 'Специалист отдела кадров'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'phone', value: '+7-900-100-01-05'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'email', value: 'orlova@example.org'});

// Атрибуты документов: название, дата создания, дата регистрации
MATCH (n:Document {number: 'ВХ-101'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'О предоставлении сведений'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'created', value: '2026-10-01'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'registered', value: '2026-10-02'});

MATCH (n:Document {number: 'ИСХ-205'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'Ответ на запрос о поставках'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'created', value: '2026-11-25'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'registered', value: '2026-11-26'});

MATCH (n:Document {number: 'ВН-033'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'О проведении инвентаризации'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'created', value: '2026-11-30'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'registered', value: '2026-12-01'});

MATCH (n:Document {number: 'ВХ-118'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'О согласовании проекта договора'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'created', value: '2026-11-18'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'registered', value: '2026-11-20'});

MATCH (n:Document {number: 'ИСХ-212'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'Приглашение к переговорам'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'created', value: '2026-11-30'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'registered', value: '2026-12-01'});

MATCH (n:Document {number: 'ВН-034'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'О графике отпусков'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'created', value: '2026-12-01'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'registered', value: '2026-12-02'});

// Атрибуты поручений: название, срок, статус
MATCH (n:Task {code: 'T-001'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'Подготовить и направить запрошенные сведения'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'dueDate', value: '2026-11-30'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'status', value: 'В работе'});

MATCH (n:Task {code: 'T-002'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'Подготовить ответ о сроках поставки'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'dueDate', value: '2026-12-05'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'status', value: 'В работе'});

MATCH (n:Task {code: 'T-003'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'Собрать сведения от подразделений'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'dueDate', value: '2026-12-15'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'status', value: 'В работе'});

MATCH (n:Task {code: 'T-004'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'Подготовить замечания к проекту договора'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'dueDate', value: '2026-12-01'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'status', value: 'В работе'});

MATCH (n:Task {code: 'T-005'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'Согласовать дату переговоров'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'dueDate', value: '2026-12-10'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'status', value: 'В работе'});

MATCH (n:Task {code: 'T-006'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'title', value: 'Подготовить проект графика отпусков'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'dueDate', value: '2026-12-20'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'status', value: 'В работе'});

// Атрибуты резолюций и изменения срока
MATCH (n:Resolution {id: 'R-001'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'text', value: 'Подготовить сведения и направить ответ'});
MATCH (n:Resolution {id: 'R-002'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'text', value: 'Представить замечания к проекту'});

MATCH (n:DeadlineChange {id: 'DC-001'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'oldDate', value: '2026-11-28'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'newDate', value: '2026-12-01'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'changedOn', value: '2026-11-25'})
MERGE (n)-[:HAS_ATTRIBUTE]->(:Attribute {key: 'reason', value: 'Ожидание дополнительных материалов'});

// При повторном наполнении восстанавливаем тестовое начальное назначение T-003.
MATCH (t:Task {code: 'T-003'})
OPTIONAL MATCH (t)-[old:ASSIGNED_TO]->()
WITH old
WHERE old IS NOT NULL
DELETE old;
MATCH (t:Task {code: 'T-003'})-[old:PREVIOUSLY_ASSIGNED_TO]->()
DELETE old;

// Связи предметной области
MATCH (d:Document {number: 'ВХ-101'}), (ty:DocumentType {code: 'DT-IN'}),
      (org:ExternalOrg {code: 'ORG-01'}), (t:Task {code: 'T-001'}),
      (assignee:Employee {id: 'E01'}), (controller:Employee {id: 'E04'}),
      (r:Resolution {id: 'R-001'}), (author:Employee {id: 'E04'})
MERGE (d)-[:HAS_TYPE]->(ty)
MERGE (d)-[:FROM_EXTERNAL]->(org)
MERGE (d)-[:HAS_TASK]->(t)
MERGE (t)-[:ASSIGNED_TO]->(assignee)
MERGE (d)-[:CONTROLLED_BY]->(controller)
MERGE (d)-[:HAS_RESOLUTION]->(r)
MERGE (r)-[:WRITTEN_BY]->(author);

MATCH (d:Document {number: 'ИСХ-205'}), (ty:DocumentType {code: 'DT-OUT'}),
      (org:ExternalOrg {code: 'ORG-02'}), (t:Task {code: 'T-002'}),
      (assignee:Employee {id: 'E02'}), (controller:Employee {id: 'E04'})
MERGE (d)-[:HAS_TYPE]->(ty)
MERGE (d)-[:TO_EXTERNAL]->(org)
MERGE (d)-[:HAS_TASK]->(t)
MERGE (t)-[:ASSIGNED_TO]->(assignee)
MERGE (d)-[:CONTROLLED_BY]->(controller);

MATCH (d:Document {number: 'ВН-033'}), (ty:DocumentType {code: 'DT-INTERNAL'}),
      (dep:Department {code: 'D-GEN'}), (creator:Employee {id: 'E04'}),
      (t:Task {code: 'T-003'}), (assignee:Employee {id: 'E05'}),
      (controller:Employee {id: 'E04'})
MERGE (d)-[:HAS_TYPE]->(ty)
MERGE (d)-[:FROM_DEPARTMENT]->(dep)
MERGE (d)-[:CREATED_BY]->(creator)
MERGE (d)-[:HAS_TASK]->(t)
MERGE (t)-[:ASSIGNED_TO]->(assignee)
MERGE (d)-[:CONTROLLED_BY]->(controller);

MATCH (d:Document {number: 'ВХ-118'}), (ty:DocumentType {code: 'DT-IN'}),
      (org:ExternalOrg {code: 'ORG-01'}), (t:Task {code: 'T-004'}),
      (assignee:Employee {id: 'E03'}), (controller:Employee {id: 'E04'}),
      (r:Resolution {id: 'R-002'}), (author:Employee {id: 'E04'}),
      (change:DeadlineChange {id: 'DC-001'})
MERGE (d)-[:HAS_TYPE]->(ty)
MERGE (d)-[:FROM_EXTERNAL]->(org)
MERGE (d)-[:HAS_TASK]->(t)
MERGE (t)-[:ASSIGNED_TO]->(assignee)
MERGE (d)-[:CONTROLLED_BY]->(controller)
MERGE (d)-[:HAS_RESOLUTION]->(r)
MERGE (r)-[:WRITTEN_BY]->(author)
MERGE (t)-[:HAS_DEADLINE_CHANGE]->(change);

MATCH (d:Document {number: 'ИСХ-212'}), (ty:DocumentType {code: 'DT-OUT'}),
      (org:ExternalOrg {code: 'ORG-01'}), (t:Task {code: 'T-005'}),
      (assignee:Employee {id: 'E01'}), (controller:Employee {id: 'E04'})
MERGE (d)-[:HAS_TYPE]->(ty)
MERGE (d)-[:TO_EXTERNAL]->(org)
MERGE (d)-[:HAS_TASK]->(t)
MERGE (t)-[:ASSIGNED_TO]->(assignee)
MERGE (d)-[:CONTROLLED_BY]->(controller);

MATCH (d:Document {number: 'ВН-034'}), (ty:DocumentType {code: 'DT-INTERNAL'}),
      (dep:Department {code: 'D-HR'}), (creator:Employee {id: 'E05'}),
      (t:Task {code: 'T-006'}), (assignee:Employee {id: 'E05'}),
      (controller:Employee {id: 'E04'})
MERGE (d)-[:HAS_TYPE]->(ty)
MERGE (d)-[:FROM_DEPARTMENT]->(dep)
MERGE (d)-[:CREATED_BY]->(creator)
MERGE (d)-[:HAS_TASK]->(t)
MERGE (t)-[:ASSIGNED_TO]->(assignee)
MERGE (d)-[:CONTROLLED_BY]->(controller);
