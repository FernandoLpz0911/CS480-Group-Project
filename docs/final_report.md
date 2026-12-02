# CS 480 Final Report: SHPE UIC Chapter Management Tool

**Team:** Fernando Lopez, Andres Popoca, Esteban Garcia Taquez, Haitian Zhu · **Date:** December 4, 2026 · **Repository:** `github.com/FernandoLpz0911/CS480-Group-Project`, tag `v1.0`

This report gathers our five deliverables into one document: the requirements (D1), the ER design (D2), the relational schema and data (D3), the queries (D4) and the front end (D5), then the revisions we made and a page of reflection. Appendix A is `schema.sql` and Appendix B is `queries.sql`, both in full. Everything here runs from the repository: `schema.sql`, `data.sql` and `queries.sql` load in that order on a clean MySQL 8.0.16+ server, and the README shows how to start the front end. The original D1–D4 documents are in `docs/`.

We did not receive written feedback on milestones M1–M4, so the revisions in Section 7 come from our own review of each milestone before starting the next.

## 1. The mini-world

SHPE UIC (the Society of Hispanic Professional Engineers at UIC) runs many events a year, and about 25 board members each control some of them. Every year the chapter sends SHPE National a report, the Chapter Management Tool (CMT): a spreadsheet that logs every event with its pillar, the SMART objectives it supports, its metrics, its organizers, its budget and a summary. Our client, the chapter's External Vice President, described the problem: people are busy, nobody fills in the sheet after each event, so the information is missing when the report is due and nobody is held accountable.

The database is the "shared notebook" he asked for. It tracks members and board positions, every event with its pillars, objectives, metrics, organizers and co-hosts, who checked in, and who registered for, attended and was sponsored to National events. It shows which events still need to be closed out and produces the per-pillar counts the National report needs.

| Part | Size |
|---|---|
| Requirements (D1) | 25: 10 data requirements, 9 constraints, 6 query requirements |
| ER design (D2) | 8 entity sets, 10 relationships (1 one-to-many, 9 many-to-many), 2 multivalued attributes |
| Schema (D3) | 19 tables in 3NF, with CHECK constraints and 2 triggers |
| Sample data (D3) | 60 members, 21 board positions, 40 events, 598 check-ins, 81 metric targets, 6 National events |
| Queries (D4) | 14, covering every required type |
| Front end (D5) | 4 features, Flask and PyMySQL, every statement parameterized |

## 2. Requirements (D1)

We interviewed the client on November 6, 2026: 16 questions in person and 5 follow-ups by text. These answers fixed the cardinalities the diagram needed:

| Question | Client's answer | Became |
|---|---|---|
| Can one event count toward more than one pillar? | It can be one or multiple. | R14, many-to-many |
| Can an event have more than one lead organizer? | Yes, more than one. | R13, "helps lead" |
| Even with several organizers, is there one main person responsible for finishing the event? | Yes. | R13, the one-to-many main organizer |
| Can one board position be held by two people? | Yes: a main chair and a co-chair who helps. | R11 |
| Do members have more than one email on file? | At times, a school email and a personal one. | R2, multivalued attribute |
| Are event metrics a fixed list? | A fixed list. | R6 entity, R16 targets |
| Are Familia, Service, Education and Resilience pillars? | Just the six pillars. | R4 |

| # | Requirement | Kind |
|---|---|---|
| R1 | A member has a unique UIN, a first and last name, a phone number and an optional unique SHPE National ID. | Data |
| R2 | A member has one or more email addresses; each address belongs to exactly one member. | Data |
| R3 | A board position has a unique ID, a unique title and a position email. | Data |
| R4 | A pillar has a unique ID and a unique name; the chapter has six. | Data |
| R5 | A SMART objective has a unique code, a description and a goal type (recruitment, retention or post-graduation). | Data |
| R6 | A metric has a unique ID, a unique name and a unit, from a fixed list. | Data |
| R7 | An event has a unique ID, name, date, location, description, planned budget (0 or more) and status (planned, completed or closed out); final cost, summary and lessons learned are added at close-out. | Data |
| R8 | An event has zero or more intended audiences. | Data |
| R9 | An organization has a unique ID, a name and a type (company, student organization or SHPE chapter). | Data |
| R10 | A National event has a unique ID, a name, a year and a location. | Data |
| R11 | A member may hold several board positions but is the main chair of at most one; a position has up to one chair and one co-chair per academic year. | Constraint |
| R12 | Every event belongs to one or more board positions; a position may be responsible for many events. | Constraint |
| R13 | Every event has exactly one main organizer, accountable for closing it out; other members may help lead. | Constraint |
| R14 | Every event counts toward at least one pillar and may count toward several. | Constraint |
| R15 | An event supports zero or more SMART objectives. | Constraint |
| R16 | An event sets at most one target per metric, with the actual value recorded after close-out. | Constraint |
| R17 | A member checks in to an event at most once, recording the time and the method (SHPE App or Google Form). | Constraint |
| R18 | An event may be co-hosted with organizations, each co-hosting with its agreement. | Constraint |
| R19 | A member may register for National events, recording attendance and a sponsorship amount (0 or more). | Constraint |
| R20 | List events past their date that are not closed out, with their positions and the main organizer's name and email. | Query |
| R21 | For each pillar, count the events held this semester, including pillars with none, and flag those under two. | Query |
| R22 | For each closed-out event, list the metrics that missed their target. | Query |
| R23 | Rank members by check-ins this semester, including members with none, with each member's latest event. | Query |
| R24 | For each board position, total the planned budget and final cost of its events and flag positions over budget. | Query |
| R25 | For a given National event, list registrants with attendance and sponsorship, the total, and who did not attend. | Query |

## 3. ER design (D2)

![The D2 ER diagram in crow's foot notation. Each line is labeled with the requirement it comes from; the one-to-many main organizer (R13) is drawn in red.](report/er_diagram.png)

| Relationship | Entities | Type | Participation | Attributes | From |
|---|---|---|---|---|---|
| holds | Member, Board Position | M:N | both partial; at most 2 holders per position per year | role, academic_year | R11 |
| is responsible for | Board Position, Event | M:N | Event total (1 or more positions) | | R12 |
| is main organizer of | Member, Event | 1:N | Event total (exactly one) | | R13 |
| helps lead | Member, Event | M:N | both partial | | R13 |
| checks in to | Member, Event | M:N | both partial; at most once per pair | check_in_time, method | R17 |
| counts toward | Event, Pillar | M:N | Event total (1 or more pillars) | | R14 |
| supports | Event, SMART Objective | M:N | both partial | | R15 |
| targets | Event, Metric | M:N | both partial; one target per pair | target_value, actual_value | R16 |
| is co-hosted with | Event, Organization | M:N | both partial | agreement | R18 |
| registers for | Member, National Event | M:N | both partial | attended, sponsorship_amount | R19 |

The three design decisions that shaped the diagram:

- **Main organizer and other lead organizers are two relationships.** A single "leads" relationship with an `is_main` flag cannot make keys enforce "exactly one main organizer per event", and accountability for closing events out is the client's main problem. "Is main organizer of" is 1:N with total participation on Event; "helps lead" stays M:N.
- **Email is a multivalued attribute and UIN is the member key.** Members have a school email and sometimes a personal one, so fixed columns would leave gaps and break on a third address. Emails change and some members have no National ID, so neither can be the key.
- **Check-ins and metric targets are relationships with attributes, not entities.** A check-in is identified by which member attended which event, so it is "checks in to" with its time and method. Metrics come from a fixed list, so Metric is an entity and the target and actual values live on "targets". National events are a separate entity because the chapter does not host them and tracks different facts about them.

## 4. Relational schema and data (D3)

Each entity set becomes a table, each multivalued attribute adds a table, each many-to-many relationship adds a table keyed by both foreign keys, and the one-to-many relationship adds a foreign-key column: 8 entity sets + 2 multivalued attributes (`member_email`, `event_audience`) + 9 many-to-many relationships + 0 for the one-to-many (`event.main_organizer_uin`) = **19 tables**. Every foreign key is NOT NULL.

- `member(uin, first_name, last_name, phone, shpe_national_id)` PK (uin); UNIQUE (shpe_national_id)
- `board_position(position_id, title, position_email)` PK (position_id); UNIQUE (title)
- `pillar(pillar_id, name)` PK (pillar_id); UNIQUE (name)
- `smart_objective(code, description, goal_type)` PK (code)
- `metric(metric_id, name, unit)` PK (metric_id); UNIQUE (name)
- `organization(org_id, name, org_type)` PK (org_id)
- `national_event(national_event_id, name, event_year, location)` PK (national_event_id); UNIQUE (name, event_year)
- `event(event_id, name, event_date, location, description, planned_budget, status, final_cost, summary, lessons_learned, main_organizer_uin)` PK (event_id); FK main_organizer_uin → member
- `member_email(email, uin)` PK (email); FK uin → member
- `event_audience(event_id, audience)` PK (event_id, audience); FK event_id → event
- `position_holding(uin, position_id, academic_year, role)` PK (uin, position_id, academic_year); UNIQUE (position_id, academic_year, role); FK uin → member; FK position_id → board_position
- `event_position(event_id, position_id)`, `event_lead(event_id, uin)`, `event_pillar(event_id, pillar_id)`, `event_objective(event_id, code)`: PK both columns; each column a FK to its table
- `check_in(uin, event_id, check_in_time, method)` PK (uin, event_id); FKs to member and event
- `event_metric(event_id, metric_id, target_value, actual_value)` PK (event_id, metric_id); FKs to event and metric
- `cohost(event_id, org_id, agreement)` PK (event_id, org_id); FKs to event and organization
- `national_registration(uin, national_event_id, attended, sponsorship_amount)` PK (uin, national_event_id); FKs to member and national_event

The rules the diagram cannot draw are enforced in `schema.sql`:

| Rule | Enforced by |
|---|---|
| R11: one chair and one co-chair per position per academic year | `uq_position_holding_role`, UNIQUE (position_id, academic_year, role) |
| R11: a member chairs at most one position per academic year | two triggers, `trg_position_holding_one_chair_insert` and `_update`, which reject a second chair row (ERROR 1644) |
| R7: status is planned, completed or closed out | `chk_event_status` |
| R7: final cost, summary and lessons learned are filled in when, and only when, the event is closed out | `chk_event_closed_out`, `chk_event_close_out_only` |
| R7, R16, R19: budgets, costs, metric values and sponsorships are 0 or more | five CHECK constraints, such as `chk_event_planned_budget` |
| R5, R9, R17: goal type, organization type and check-in method come from fixed lists | `chk_smart_objective_goal_type`, `chk_organization_org_type`, `chk_check_in_method` |
| R13: exactly one main organizer | `event.main_organizer_uin` NOT NULL with `fk_event_main_organizer_uin` |

Deleting an event deletes its rows in the eight tables that reference it (ON DELETE CASCADE). Deleting a member deletes their emails, holdings, check-ins, lead roles and registrations, but MySQL refuses while the member is the main organizer of an event (ON DELETE RESTRICT), so no event loses the person accountable for it. Lookup rows (positions, pillars, objectives, metrics, organizations) cannot be deleted while in use.

Three sides of the design are "one or more", which keys cannot enforce: every event counts toward a pillar (R14) and belongs to a position (R12), and every member has an email (R2). A foreign key stops a row that points nowhere, but it cannot require a matching row to exist. These rules belong to the application: the D5 form inserts an event together with its pillar and position rows in one transaction and refuses an event with none, and `tests/checks.sql` checks that the sample data breaks none of the three.

**Normalization.** For each table we listed every functional dependency; a table is in 3NF when the left side of every dependency is a key (the primary key or a UNIQUE candidate key). All 19 tables pass. The interesting case was `position_holding`: an earlier draft stored a `chair_uin` column computed from uin and role, which gave the dependency (uin, role) → chair_uin with a left side that is not a key. We dropped the column and enforce R11 with triggers instead (Section 8). The full analysis is in D3.

**Sample data.** `data.sql` is generated by `tools/gen_data.py` with a fixed seed, so it is the same on every run. Every table has at least 20 rows except the short fixed lists, which keep their real size (6 pillars, 5 objectives, 6 metrics, 6 National events). Pillar names, position titles and objective texts are the chapter's real ones; every member, UIN, email, phone number and organization is made up. The data includes the cases the queries need: events past their date and not closed out, a pillar with no events this semester, missed metric targets, members with no check-ins, positions over budget and registrants who did not attend.

![The 19 tables, drawn from schema.sql. Each line is a foreign key; red is the one-to-many main organizer, the only relationship stored as a column.](m3/schema_diagram.png)

## 5. Queries (D4)

`queries.sql` holds 14 queries, each answering numbered requirements. They use 2026-11-29 as the reference date so the results reproduce after the semester ends (the front end uses `CURDATE()`), and Q13 inserts a demo event that Q14 deletes, so the data ends unchanged.

| Required type | Min | Ours | Queries |
|---|---|---|---|
| join of 3 or more tables | 2 | 11 | Q1, Q3–Q12 |
| GROUP BY with HAVING | 2 | 2 | Q8, Q12 |
| subquery or CTE | 2 | 8 | Q4, Q5, Q6, Q9–Q12, Q14 |
| window function with PARTITION BY | 2 | 4 | Q5, Q7, Q10, Q11 |
| outer join keeping unmatched rows | 1 | 5 | Q3, Q5, Q6, Q9, Q12 |
| INSERT/UPDATE/DELETE through a foreign key | 1 | 2 | Q13, Q14 |
| CREATE VIEW used by a later query | 1 | 1 | Q1, used by Q2 and the front end |
| transaction (START TRANSACTION … COMMIT) | 1 | 1 | Q13 |

| Query | Requirements | Task |
|---|---|---|
| Q1 | R7, R12, R13, R14 | Create the view `v_event_summary`; list upcoming planned events |
| Q2 | R20, R2 | Past events not closed out, with the main organizer's phone and emails |
| Q3 | R4, R14, R21 | Events held per pillar this semester, pillars with none included, fewer than two flagged |
| Q4 | R6, R16, R22 | Missed metric targets on closed-out events, lowest percentage first |
| Q5 | R1, R7, R17, R23 | All members ranked by check-ins this semester, with their latest event |
| Q6 | R3, R7, R12, R24 | Budget and cost per board position, overruns flagged |
| Q7 | R1, R10, R19, R25 | Registrants, attendance and sponsorship for one National event |
| Q8 | R9, R18 | Organizations that co-hosted at least two events |
| Q9 | R5, R7, R15, R17 | Events with above-average attendance and the objectives they support |
| Q10 | R4, R7, R14 | The two latest events per pillar |
| Q11 | R3, R7, R12 | Each position's two costliest closed-out events, with running spend |
| Q12 | R1, R11, R17 | Members with 13 or more check-ins, their check-in methods and 2026–27 role |
| Q13 | R7, R8, R12, R14, R16 | Create a planned event with its positions, pillars, audiences and target in one transaction |
| Q14 | R7, R8, R12, R14, R16 | Delete that event and show ON DELETE CASCADE removing its child rows |

Q3 is the report the front end runs. Its task, SQL and result (the front end passes the two dates as parameters):

```
SELECT p.pillar_id, p.name AS pillar_name, COUNT(e.event_id) AS events_held,
       CASE WHEN COUNT(e.event_id) < 2 THEN 'Yes' ELSE 'No' END AS below_two
FROM pillar p
LEFT JOIN event_pillar ep ON ep.pillar_id = p.pillar_id
LEFT JOIN event e ON e.event_id = ep.event_id
  AND e.event_date BETWEEN '2026-08-01' AND '2026-12-31'
  AND e.status IN ('completed', 'closed out')
GROUP BY p.pillar_id, p.name
ORDER BY events_held ASC, p.pillar_id;
```

| pillar_id | pillar_name | events_held | below_two |
|---|---|---|---|
| 6 | Student/Professional Chapter Interaction | 0 | Yes |
| 3 | Leadership Development | 1 | Yes |
| 5 | Outreach & Community Service | 2 | No |
| 4 | Chapter Development | 3 | No |
| 1 | Academic Development | 4 | No |
| 2 | Professional Development | 4 | No |

The date and status conditions sit in the ON clause of the second LEFT JOIN, not in WHERE. In WHERE they would remove the pillar whose events all fall outside the window, and that pillar, with its 0, is the answer the National report needs most.

## 6. Front end (D5)

A small Flask application (`app/`) runs the queries live against the database. `app/db.py` opens the connection from environment variables in `.env` and runs each statement through PyMySQL with `%s` placeholders and a tuple of parameters; there is no ORM and no SQL built from strings. In the search, the `LIKE` pattern is built in Python (`'%' + term + '%'`) and passed as a parameter, so typing `' OR 1=1 --` finds nothing instead of every row.

| Feature | Route | SQL | Requirements |
|---|---|---|---|
| Events list | `/` | Reads the D4 view `v_event_summary`; flags past events that are not closed out | R20 |
| Search | `/search` | Event name `LIKE %s`, optionally filtered by pillar; shows the result count and a no-matches message | R7, R14 |
| Pillar report | `/report` | D4 Q3 with the semester window as two parameters; shows the SQL under the result | R21 |
| New event | `/events/new` | D4 Q13's transaction: the event, then one row per pillar, position and metric target | R7, R12, R13, R14, R16 |

The insert form runs `START TRANSACTION`, takes the next ID with `SELECT COALESCE(MAX(event_id), 0) + 1 FROM event FOR UPDATE` (IDs are not AUTO_INCREMENT; the lock stops two saves from taking the same ID), inserts the event and its link rows, and commits. It refuses an event with no pillar or no position before any SQL runs, since keys cannot require them (Section 4). On a MySQL error it rolls back and shows the form again with the user's input kept and MySQL's own code and message, for example:

```
No member has that organizer UIN. Nothing was saved: the transaction was rolled back.
MySQL error 1452: Cannot add or update a child row: a foreign key constraint fails
(`shpe_cmt`.`event`, CONSTRAINT `fk_event_main_organizer_uin` FOREIGN KEY (`main_organizer_uin`)
REFERENCES `member` (`uin`) ON DELETE RESTRICT)
```

A negative budget shows error 3819 from `chk_event_planned_budget` the same way. `tests/smoke_frontend.py` checks all four pages, submits each failure case and confirms that no partial rows were saved, then creates one event and deletes it. The README gives the PowerShell commands to install, configure and run the app, and we tested them from a clean clone of the repository. `run_demo.ps1` does the whole sequence in one command for the live demo.

![The Events page: 40 events read live from the view, with the 5 past events not closed out flagged. The Pillar report shows Section 5's result the same way, with its SQL and two date parameters under the table.](report/d5_events.png)

## 7. Revisions after our milestone reviews

We received no written feedback on M1–M4, so before starting each deliverable we reviewed the one before it against the course rubric. These are the changes that came out of those reviews:

- **D1, follow-up questions (November 6).** Five follow-up questions, answered by text the same day, settled points the interview left open: the pillar list is exactly six (Familia, Service, Education and Resilience are core values, not pillars), an event can belong to several board positions, a member can co-chair a second position, and there is always one main person responsible for finishing an event. The last answer is what split R13 in D2.
- **D3, close-out rule (November 22).** The first schema only required final cost, summary and lessons learned once an event was closed out. D1 and D2 say they are added at close-out, so we added `chk_event_close_out_only`: the fields must also be empty before then.
- **D3, the R11 chair rule (November 23).** We replaced a computed `chair_uin` column on `position_holding`, which broke 3NF, with two triggers, and rebuilt the D3 document with the full SQL as appendices.
- **D4 (November 29).** Queries that depend on "today" use a fixed reference date so the results in the document can be reproduced, and the insert-and-delete pair Q13/Q14 leaves the data as it was.
- **D5 (November 29–30).** A browser check at projector size led to requirement tags on every page, the report's SQL shown by default, and two layout fixes; the README was tested from a clean clone.

## 8. Reflection

### What changed between D1 and D3, and why

The requirements did not change much between D1 and D3; what changed was where each rule lives. "Every event has exactly one main organizer" was one sentence in D1, became its own one-to-many relationship in D2 so that keys could enforce it, and became a NOT NULL foreign key with ON DELETE RESTRICT in D3, so the database itself refuses to delete a member who still owes an event its close-out. The chair rule in R11 went the other way: we first tried to express it with a column and a unique key, found that the column broke 3NF, and moved it into triggers. And the "one or more" sides (R2, R12, R14) taught us the limit of keys: D2 had to draw them as zero or more, D3 documented that keys cannot require a matching row, and D5 enforces R12 and R14 in the transaction that creates an event. R2 stays a check on the data, since the app has no form for adding members.

### The hardest query: Q5

R23 asks for every member ranked by check-ins this semester, including members with none, together with the latest event each member attended in any semester.

```
WITH member_attendance AS (
  SELECT c.uin, e.name AS event_name, e.event_date,
    SUM(CASE WHEN e.event_date BETWEEN '2026-08-01' AND '2026-12-31' THEN 1 ELSE 0 END)
      OVER (PARTITION BY c.uin) AS fall_check_ins,
    ROW_NUMBER() OVER (PARTITION BY c.uin ORDER BY e.event_date DESC, e.event_id DESC) AS recency_rank
  FROM check_in c JOIN event e ON e.event_id = c.event_id
)
SELECT RANK() OVER (ORDER BY COALESCE(a.fall_check_ins, 0) DESC) AS attendance_rank,
       m.uin, CONCAT(m.first_name, ' ', m.last_name) AS member_name,
       COALESCE(a.fall_check_ins, 0) AS fall_check_ins,
       a.event_name AS latest_event, a.event_date AS latest_event_date
FROM member m
LEFT JOIN member_attendance a ON a.uin = m.uin AND a.recency_rank = 1
ORDER BY attendance_rank, m.uin;
```

| attendance_rank | member_name | fall_check_ins | latest_event | latest_event_date |
|---|---|---|---|---|
| 1 | Oscar Cabrera | 7 | Grad School Q&A | 2026-11-18 |
| 2 | Ricardo Mendoza | 6 | Grad School Q&A | 2026-11-18 |
| 2 | Elena Peña | 6 | Grad School Q&A | 2026-11-18 |
| 7 | Sofia Medina | 5 | Convention Send-off Meeting | 2026-11-05 |
| 55 | Alan Estrada | 0 | NULL | NULL |
| 55 | Noemi Cruz | 0 | NULL | NULL |

(6 of 60 rows: five members tie at rank 2, so the next rank is 7.) Three details make it correct, and each is an easy mistake:

- **The semester filter belongs inside the window, not in WHERE.** Filtering `WHERE event_date` to the semester would also hide every earlier event, so a member whose last visit was last spring would lose their "latest event". Counting with `SUM(CASE …) OVER (PARTITION BY uin)` keeps every row while counting only this semester's.
- **`recency_rank = 1` belongs in the ON clause.** In WHERE it filters out the NULLs that the LEFT JOIN produces, which silently turns it back into an inner join and drops exactly the members R23 asks about, the ones with no check-ins.
- **Rank on `COALESCE(…, 0)`.** Members who never checked in get NULL, not 0, so without COALESCE they would rank apart from members with zero this semester instead of tying with them at the bottom.

The general lesson: with outer joins, where a condition goes changes the answer, and window functions let one query count, rank and pick the latest row without collapsing the rows it needs.

### What we would build with one more week: a close-out page

The client's real problem is the step after the event, and our front end does not reach it yet. The schema already enforces close-out (`chk_event_closed_out` rejects a closed-out event without its final cost, summary and lessons learned), and the Events page flags every event that needs it, but closing one out still takes SQL. A close-out page would open from a flagged event, collect the final cost, summary, lessons learned and the actual value for each metric target, and save them in one transaction: an `UPDATE event … SET status = 'closed out'` guarded by `WHERE status <> 'closed out'`, then one `UPDATE event_metric` per target. A missing field would surface MySQL's own error 3819, just as the insert form does. That one page would turn the "Needs close-out" flag into a workflow, and it would feed R22's missed-target report directly from what the organizers enter.
