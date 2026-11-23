# CS 480 D3 Schema: SHPE UIC Chapter Management Tool

**Team:** Fernando Lopez, Andres Popoca, Esteban Garcia Taquez, Haitian Zhu · **Date:** November 23, 2026

This is the relational schema for the D2 ER design, in MySQL 8. `schema.sql` creates the `shpe_cmt` database and its 19 tables, and `data.sql` loads the sample data: `mysql < schema.sql; mysql < data.sql`. R1–R19 are the D1 requirements. Appendix A is `schema.sql` in full, and Appendix B is the start of every `INSERT` in `data.sql` with its row count.

## Tables

One line per table, as in the lecture slides: the table and its columns, then its primary key (PK), its other candidate keys (UNIQUE) and its foreign keys (FK column → referenced table). Every foreign key is NOT NULL.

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
- `event_position(event_id, position_id)` PK (event_id, position_id); FK event_id → event; FK position_id → board_position
- `event_lead(event_id, uin)` PK (event_id, uin); FK event_id → event; FK uin → member
- `check_in(uin, event_id, check_in_time, method)` PK (uin, event_id); FK uin → member; FK event_id → event
- `event_pillar(event_id, pillar_id)` PK (event_id, pillar_id); FK event_id → event; FK pillar_id → pillar
- `event_objective(event_id, code)` PK (event_id, code); FK event_id → event; FK code → smart_objective
- `event_metric(event_id, metric_id, target_value, actual_value)` PK (event_id, metric_id); FK event_id → event; FK metric_id → metric
- `cohost(event_id, org_id, agreement)` PK (event_id, org_id); FK event_id → event; FK org_id → organization
- `national_registration(uin, national_event_id, attended, sponsorship_amount)` PK (uin, national_event_id); FK uin → member; FK national_event_id → national_event

## Table count

8 entity sets + 2 multivalued attributes (`member_email`, `event_audience`) + 9 many-to-many relationships + 0 for the one-to-many (`event.main_organizer_uin`) = 19 tables.

## Constraints

The rules D2 could not draw are enforced in the schema. CHECK constraints need MySQL 8.0.16 or later.

| Rule | Enforced by |
|---|---|
| R11: a position has one chair and one co-chair per academic year | `uq_position_holding_role`: UNIQUE (position_id, academic_year, role) |
| R11: a member chairs at most one position per academic year | `trg_position_holding_one_chair_insert`, `trg_position_holding_one_chair_update`: triggers that reject a second 'chair' row for the same member and academic year (ERROR 1644). A key can't express this rule without a column derived from role, which would break 3NF (see Normalization) |
| R11: a holding's role is chair or co-chair | `chk_position_holding_role` |
| R7: status is planned, completed or closed out | `chk_event_status` |
| R7: final cost, summary and lessons learned are filled in when, and only when, the event is closed out | `chk_event_closed_out`, `chk_event_close_out_only` |
| R7, R16, R19: budgets, costs, metric values and sponsorships are 0 or more | `chk_event_planned_budget`, `chk_event_final_cost`, `chk_event_metric_target_value`, `chk_event_metric_actual_value`, `chk_national_registration_sponsorship_amount` |
| R5, R9, R17: goal type, organization type and check-in method come from fixed lists | `chk_smart_objective_goal_type`, `chk_organization_org_type`, `chk_check_in_method` |
| R13: every event has exactly one main organizer | `event.main_organizer_uin` is NOT NULL, with `fk_event_main_organizer_uin` |
| R16, R17: one target per event and metric; one check-in per member and event | the primary keys of `event_metric` and `check_in` |

Deleting an event deletes its rows in the 8 tables that reference it (ON DELETE CASCADE), and deleting a National event deletes its registrations. Deleting a member deletes their emails, board position holdings, check-ins, lead roles and National registrations, but MySQL refuses while the member is the main organizer of an event (ON DELETE RESTRICT), so no event loses the person accountable for it. Board positions, pillars, objectives, metrics and organizations can't be deleted while a row still uses them.

## Rules keys can't enforce

Three sides of the design are one or more, and keys can't enforce that: every event counts toward at least one pillar (R14) and belongs to at least one board position (R12), and every member has at least one email address (R2). A foreign key stops a row that points nowhere, but it can't require a matching row to exist, so the diagram draws these sides as zero or more. The front end enforces the rules by inserting an event together with its `event_pillar` and `event_position` rows, and a member together with their first `member_email` row, in one transaction. `tests/checks.sql` checks that no event or member in the data breaks them.

## Normalization

For each table: the table with its primary key, all of its functional dependencies (FDs), and the conclusion. A table is in 3NF when the left side of every FD is a key of the table: the primary key or a candidate key from a UNIQUE constraint. Then no non-key column depends on part of a key (a partial dependency) or on another non-key column (a transitive dependency).

| Table and primary key | Functional dependencies | Conclusion |
|---|---|---|
| `member(uin, first_name, last_name, phone, shpe_national_id)` PK (uin) | uin → first_name, last_name, phone, shpe_national_id; shpe_national_id → uin, first_name, last_name, phone | shpe_national_id is UNIQUE, so both left sides are keys. Names and phone numbers determine nothing. 3NF |
| `board_position(position_id, title, position_email)` PK (position_id) | position_id → title, position_email; title → position_id, position_email | title is UNIQUE, so both left sides are keys. 3NF |
| `pillar(pillar_id, name)` PK (pillar_id) | pillar_id → name; name → pillar_id | name is UNIQUE, so both left sides are keys. 3NF |
| `smart_objective(code, description, goal_type)` PK (code) | code → description, goal_type | The left side is the key. goal_type determines nothing: O3 and O5 are both retention. 3NF |
| `metric(metric_id, name, unit)` PK (metric_id) | metric_id → name, unit; name → metric_id, unit | name is UNIQUE, so both left sides are keys. unit determines nothing: two metrics count people. 3NF |
| `organization(org_id, name, org_type)` PK (org_id) | org_id → name, org_type | The left side is the key. Names are not unique and many organizations share a type, so neither determines anything. 3NF |
| `national_event(national_event_id, name, event_year, location)` PK (national_event_id) | national_event_id → name, event_year, location; (name, event_year) → national_event_id, location | (name, event_year) is UNIQUE, so both left sides are keys. name alone determines nothing: the location changes every year. 3NF |
| `event(event_id, name, event_date, location, description, planned_budget, status, final_cost, summary, lessons_learned, main_organizer_uin)` PK (event_id) | event_id → name, event_date, location, description, planned_budget, status, final_cost, summary, lessons_learned, main_organizer_uin | The left side is the key. The organizer's name and contact details live in `member`, so no column here depends on main_organizer_uin, and event names repeat across years, so name determines nothing. 3NF |
| `member_email(email, uin)` PK (email) | email → uin | The left side is the key: each address belongs to one member, and a member can have several. 3NF |
| `event_audience(event_id, audience)` PK (event_id, audience) | none (every column is in the key) | There are no non-key columns, so there can be no partial or transitive dependencies. 3NF |
| `position_holding(uin, position_id, academic_year, role)` PK (uin, position_id, academic_year) | (uin, position_id, academic_year) → role; (position_id, academic_year, role) → uin | (position_id, academic_year, role) is UNIQUE (one chair and one co-chair per position per year), so both left sides are keys. No part of the key determines role: a member can chair one position and co-chair another. An earlier draft had a `chair_uin` column computed from uin and role, which gave (uin, role) → chair_uin with a left side that is not a key; it was dropped, and triggers enforce R11 instead. 3NF |
| `event_position(event_id, position_id)` PK (event_id, position_id) | none (every column is in the key) | There are no non-key columns, so there can be no partial or transitive dependencies. 3NF |
| `event_lead(event_id, uin)` PK (event_id, uin) | none (every column is in the key) | There are no non-key columns, so there can be no partial or transitive dependencies. 3NF |
| `check_in(uin, event_id, check_in_time, method)` PK (uin, event_id) | (uin, event_id) → check_in_time, method | The left side is the full key: neither the member nor the event alone fixes the time or the method. 3NF |
| `event_pillar(event_id, pillar_id)` PK (event_id, pillar_id) | none (every column is in the key) | There are no non-key columns, so there can be no partial or transitive dependencies. 3NF |
| `event_objective(event_id, code)` PK (event_id, code) | none (every column is in the key) | There are no non-key columns, so there can be no partial or transitive dependencies. 3NF |
| `event_metric(event_id, metric_id, target_value, actual_value)` PK (event_id, metric_id) | (event_id, metric_id) → target_value, actual_value | The left side is the full key: a target belongs to the event–metric pair, not to either half. 3NF |
| `cohost(event_id, org_id, agreement)` PK (event_id, org_id) | (event_id, org_id) → agreement | The left side is the full key: the agreement belongs to the event–organization pair. 3NF |
| `national_registration(uin, national_event_id, attended, sponsorship_amount)` PK (uin, national_event_id) | (uin, national_event_id) → attended, sponsorship_amount | The left side is the full key: attendance and sponsorship belong to the member–National event pair. 3NF |

All 19 tables are in 3NF.

## Sample data

`data.sql` is generated by `tools/gen_data.py` with a fixed random seed, so it is identical on every run. Every table has at least 20 rows except four short fixed lists that keep their real size: 6 pillars, 5 SMART objectives (O1, O2, O3, O5 and O6 in the chapter's CMT), 6 metrics and 6 National events. Pillar names, board position titles and objective texts are the chapter's real ones; every member, UIN, email address, phone number, organization and place is made up. The data includes the cases the D4 queries need: events past their date that are not closed out (R20), a pillar with no events this semester and one with only one (R21), missed metric targets (R22), members with no check-ins (R23), positions over budget (R24) and members who registered for a National event but did not attend (R25).

## Schema diagram

![Schema diagram](schema_diagram.png)

Drawn from `schema.sql` by `tools/build_d3.py`. Each box is a table: primary-key columns are underlined, and PK, FK and UQ (unique) are marked on the right. Each line is a foreign key, drawn from the foreign-key column: two bars at the referenced table mean exactly one (every foreign key is NOT NULL), and a circle with a crow's foot at the referencing table means zero or more. Red: the one-to-many main organizer, the only relationship stored as a column (`event.main_organizer_uin`) instead of its own table. The composite UNIQUE constraints on `national_event` and `position_holding` are in the table list.
