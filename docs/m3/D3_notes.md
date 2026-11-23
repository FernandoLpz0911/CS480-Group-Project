# CS 480 D3 Schema: SHPE UIC Chapter Management Tool

**Team:** Fernando Lopez, Andres Popoca, Esteban Garcia Taquez, Haitian Zhu · **Date:** November 23, 2026

This is the relational schema for the D2 ER design, in MySQL 8. `schema.sql` creates the `shpe_cmt` database and its 19 tables, and `data.sql` loads the sample data: `mysql < schema.sql; mysql < data.sql`. R1–R19 are the D1 requirements.

## Tables

One line per table: the table and its columns, then its keys. UNIQUE marks the other candidate keys. Every foreign key is NOT NULL.

| Table | Keys |
|---|---|
| `member(uin, first_name, last_name, phone, shpe_national_id)` | PK (uin); UNIQUE (shpe_national_id) |
| `board_position(position_id, title, position_email)` | PK (position_id); UNIQUE (title) |
| `pillar(pillar_id, name)` | PK (pillar_id); UNIQUE (name) |
| `smart_objective(code, description, goal_type)` | PK (code) |
| `metric(metric_id, name, unit)` | PK (metric_id); UNIQUE (name) |
| `organization(org_id, name, org_type)` | PK (org_id) |
| `national_event(national_event_id, name, event_year, location)` | PK (national_event_id); UNIQUE (name, event_year) |
| `event(event_id, name, event_date, location, description, planned_budget, status, final_cost, summary, lessons_learned, main_organizer_uin)` | PK (event_id); FK main_organizer_uin → member |
| `member_email(email, uin)` | PK (email); FK uin → member |
| `event_audience(event_id, audience)` | PK (event_id, audience); FK event_id → event |
| `position_holding(uin, position_id, academic_year, role, chair_uin)` | PK (uin, position_id, academic_year); UNIQUE (position_id, academic_year, role); UNIQUE (chair_uin, academic_year); FK uin → member; FK position_id → board_position |
| `event_position(event_id, position_id)` | PK (event_id, position_id); FK event_id → event; FK position_id → board_position |
| `event_lead(event_id, uin)` | PK (event_id, uin); FK event_id → event; FK uin → member |
| `check_in(uin, event_id, check_in_time, method)` | PK (uin, event_id); FK uin → member; FK event_id → event |
| `event_pillar(event_id, pillar_id)` | PK (event_id, pillar_id); FK event_id → event; FK pillar_id → pillar |
| `event_objective(event_id, code)` | PK (event_id, code); FK event_id → event; FK code → smart_objective |
| `event_metric(event_id, metric_id, target_value, actual_value)` | PK (event_id, metric_id); FK event_id → event; FK metric_id → metric |
| `cohost(event_id, org_id, agreement)` | PK (event_id, org_id); FK event_id → event; FK org_id → organization |
| `national_registration(uin, national_event_id, attended, sponsorship_amount)` | PK (uin, national_event_id); FK uin → member; FK national_event_id → national_event |

## Table count

8 entity sets + 2 multivalued attributes (`member_email`, `event_audience`) + 9 many-to-many relationships + 0 for the one-to-many (`event.main_organizer_uin`) = 19 tables.

## Constraints

The rules D2 could not draw are enforced in the schema. CHECK constraints need MySQL 8.0.16 or later.

| Rule | Enforced by |
|---|---|
| R11: a position has one chair and one co-chair per academic year | `uq_position_holding_role`: UNIQUE (position_id, academic_year, role) |
| R11: a member chairs at most one position per academic year | `uq_position_holding_chair`: UNIQUE (chair_uin, academic_year). `chair_uin` is a generated column that holds the UIN when role is 'chair' and NULL otherwise; UNIQUE allows any number of NULLs |
| R11: a holding's role is chair or co-chair | `chk_position_holding_role` |
| R7: status is planned, completed or closed out | `chk_event_status` |
| R7: final cost, summary and lessons learned are filled in when, and only when, the event is closed out | `chk_event_closed_out`, `chk_event_close_out_only` |
| R7, R16, R19: budgets, costs, metric values and sponsorships are 0 or more | `chk_event_planned_budget`, `chk_event_final_cost`, `chk_event_metric_target_value`, `chk_event_metric_actual_value`, `chk_national_registration_sponsorship_amount` |
| R5, R9, R17: goal type, organization type and check-in method come from fixed lists | `chk_smart_objective_goal_type`, `chk_organization_org_type`, `chk_check_in_method` |
| R13: every event has exactly one main organizer | `event.main_organizer_uin` is NOT NULL, with `fk_event_main_organizer_uin` |
| R16, R17: one target per event and metric; one check-in per member and event | the primary keys of `event_metric` and `check_in` |

Deleting an event deletes its rows in the 8 tables that reference it (ON DELETE CASCADE), and deleting a National event deletes its registrations. Deleting a member deletes their emails, check-ins, lead roles and National registrations, but MySQL refuses while the member is the main organizer of an event or holds a board position (ON DELETE RESTRICT), so the record of who is accountable can't disappear. `position_holding.uin` has to be RESTRICT anyway: MySQL does not allow CASCADE on a column that a stored generated column (`chair_uin`) is computed from. Board positions, pillars, objectives, metrics and organizations can't be deleted while a row still uses them.

## Rules keys can't enforce

Three sides of the design are one or more, and keys can't enforce that: every event counts toward at least one pillar (R14) and belongs to at least one board position (R12), and every member has at least one email address (R2). A foreign key stops a row that points nowhere, but it can't require a matching row to exist, so the diagram draws these sides as zero or more. The front end enforces the rules by inserting an event together with its `event_pillar` and `event_position` rows, and a member together with their first `member_email` row, in one transaction. `tests/checks.sql` checks that no event or member in the data breaks them.

## Normalization

Each entity table has a single-column key that every other column depends on, and no column depends on another non-key column, so it is in 3NF. Each junction table has a composite key, and its extra columns depend on the whole key (2NF) and on nothing else (3NF). All 19 tables are in 3NF.

| Table | Key | Check |
|---|---|---|
| `member` | uin | first_name, last_name, phone and shpe_national_id depend on the UIN alone. shpe_national_id is also unique (a second candidate key), so it creates no transitive dependency. 3NF |
| `board_position` | position_id | title is a second candidate key; position_email depends only on the position. 3NF |
| `pillar` | pillar_id | name is a second candidate key. 3NF |
| `smart_objective` | code | description and goal_type depend only on the code. 3NF |
| `metric` | metric_id | name is a second candidate key; unit depends only on the metric. 3NF |
| `organization` | org_id | name and org_type depend only on the organization (names are not unique). 3NF |
| `national_event` | national_event_id | (name, event_year) is a second candidate key; location depends on the event. 3NF |
| `event` | event_id | Every column describes this event. The organizer's name and email live in `member`, so no column depends on main_organizer_uin. 3NF |
| `member_email` | email | Each address belongs to one member, so uin depends on the key. 3NF |
| `event_audience` | (event_id, audience) | No non-key columns. 3NF |
| `position_holding` | (uin, position_id, academic_year) | role depends on the whole key: this member's role in this position this year. chair_uin is derived: a stored generated column computed from role and uin, kept only so a UNIQUE index can enforce R11. MySQL recomputes it on every write, so it can't disagree with role. The stored columns are in 3NF |
| `event_position` | (event_id, position_id) | No non-key columns. 3NF |
| `event_lead` | (event_id, uin) | No non-key columns. 3NF |
| `check_in` | (uin, event_id) | check_in_time and method describe one member's check-in at one event, so they depend on the whole key and on nothing else. 3NF |
| `event_pillar` | (event_id, pillar_id) | No non-key columns. 3NF |
| `event_objective` | (event_id, code) | No non-key columns. 3NF |
| `event_metric` | (event_id, metric_id) | target_value and actual_value belong to the event–metric pair, not to either half. 3NF |
| `cohost` | (event_id, org_id) | agreement belongs to the event–organization pair. 3NF |
| `national_registration` | (uin, national_event_id) | attended and sponsorship_amount belong to the member–National event pair. 3NF |

## Sample data

`data.sql` is generated by `tools/gen_data.py` with a fixed random seed, so it is identical on every run. Every table has at least 20 rows except four short fixed lists that keep their real size: 6 pillars, 5 SMART objectives (O1, O2, O3, O5 and O6 in the chapter's CMT), 6 metrics and 6 National events. Pillar names, board position titles and objective texts are the chapter's real ones; every member, UIN, email address, phone number, organization and place is made up. The data includes the cases the D4 queries need: events past their date that are not closed out (R20), a pillar with no events this semester and one with only one (R21), missed metric targets (R22), members with no check-ins (R23), positions over budget (R24) and members who registered for a National event but did not attend (R25).

## Schema diagram

![Schema diagram](schema_diagram.png)

Drawn from `schema.sql` by `tools/build_d3.py`. Each box is a table: primary-key columns are underlined, and PK, FK, UQ (unique) and derived (generated column) are marked on the right. Each line is a foreign key, drawn from the foreign-key column: two bars at the referenced table mean exactly one (every foreign key is NOT NULL), and a circle with a crow's foot at the referencing table means zero or more. Red: the one-to-many main organizer, the only relationship stored as a column (`event.main_organizer_uin`) instead of its own table. The composite UNIQUE constraints on `national_event` and `position_holding` are in the table list.
