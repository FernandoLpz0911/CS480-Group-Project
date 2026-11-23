-- CS 480 M3: SHPE UIC Chapter Management Tool schema. MySQL 8.0.16+ (CHECK constraints enforced).
-- Load on a clean server: mysql < schema.sql; mysql < data.sql
-- 19 tables = 8 entity sets + 2 multivalued attributes + 9 M:N relationships (+0 for the 1:N main organizer, a FK on event).

DROP DATABASE IF EXISTS shpe_cmt;
CREATE DATABASE shpe_cmt CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
USE shpe_cmt;

-- Entity sets ---------------------------------------------------------------

CREATE TABLE member (                                   -- R1
  uin              CHAR(9)     NOT NULL,
  first_name       VARCHAR(50) NOT NULL,
  last_name        VARCHAR(50) NOT NULL,
  phone            VARCHAR(20) NOT NULL,
  shpe_national_id VARCHAR(20) NULL,
  PRIMARY KEY (uin),
  CONSTRAINT uq_member_shpe_national_id UNIQUE (shpe_national_id)
) ENGINE=InnoDB;

CREATE TABLE board_position (                           -- R3
  position_id    INT          NOT NULL,
  title          VARCHAR(60)  NOT NULL,
  position_email VARCHAR(100) NOT NULL,
  PRIMARY KEY (position_id),
  CONSTRAINT uq_board_position_title UNIQUE (title)
) ENGINE=InnoDB;

CREATE TABLE pillar (                                   -- R4
  pillar_id INT         NOT NULL,
  name      VARCHAR(60) NOT NULL,
  PRIMARY KEY (pillar_id),
  CONSTRAINT uq_pillar_name UNIQUE (name)
) ENGINE=InnoDB;

CREATE TABLE smart_objective (                          -- R5
  code        CHAR(2)      NOT NULL,
  description VARCHAR(255) NOT NULL,
  goal_type   VARCHAR(20)  NOT NULL,
  PRIMARY KEY (code),
  CONSTRAINT chk_smart_objective_goal_type CHECK (goal_type IN ('recruitment','retention','post-graduation'))
) ENGINE=InnoDB;

CREATE TABLE metric (                                   -- R6
  metric_id INT         NOT NULL,
  name      VARCHAR(50) NOT NULL,
  unit      VARCHAR(20) NOT NULL,
  PRIMARY KEY (metric_id),
  CONSTRAINT uq_metric_name UNIQUE (name)
) ENGINE=InnoDB;

CREATE TABLE organization (                             -- R9
  org_id   INT          NOT NULL,
  name     VARCHAR(100) NOT NULL,
  org_type VARCHAR(20)  NOT NULL,
  PRIMARY KEY (org_id),
  CONSTRAINT chk_organization_org_type CHECK (org_type IN ('company','student org','SHPE chapter'))
) ENGINE=InnoDB;

CREATE TABLE national_event (                           -- R10
  national_event_id INT          NOT NULL,
  name              VARCHAR(100) NOT NULL,
  event_year        SMALLINT     NOT NULL,
  location          VARCHAR(100) NOT NULL,
  PRIMARY KEY (national_event_id),
  CONSTRAINT uq_national_event_name_year UNIQUE (name, event_year)
) ENGINE=InnoDB;

CREATE TABLE event (                                    -- R7; main organizer is the 1:N of R13
  event_id           INT          NOT NULL,
  name               VARCHAR(100) NOT NULL,
  event_date         DATE         NOT NULL,
  location           VARCHAR(100) NOT NULL,
  description        TEXT         NOT NULL,
  planned_budget     DECIMAL(8,2) NOT NULL DEFAULT 0,
  status             VARCHAR(12)  NOT NULL DEFAULT 'planned',
  final_cost         DECIMAL(8,2) NULL,
  summary            TEXT         NULL,
  lessons_learned    TEXT         NULL,
  main_organizer_uin CHAR(9)      NOT NULL,
  PRIMARY KEY (event_id),
  CONSTRAINT fk_event_main_organizer_uin FOREIGN KEY (main_organizer_uin)
    REFERENCES member (uin) ON DELETE RESTRICT,
  CONSTRAINT chk_event_planned_budget CHECK (planned_budget >= 0),
  CONSTRAINT chk_event_final_cost CHECK (final_cost >= 0),
  CONSTRAINT chk_event_status CHECK (status IN ('planned','completed','closed out')),
  CONSTRAINT chk_event_closed_out CHECK (status <> 'closed out'
    OR (final_cost IS NOT NULL AND summary IS NOT NULL AND lessons_learned IS NOT NULL)),
  CONSTRAINT chk_event_close_out_only CHECK (status = 'closed out'      -- D2: filled in only when closed out
    OR (final_cost IS NULL AND summary IS NULL AND lessons_learned IS NULL))
) ENGINE=InnoDB;

-- Multivalued attributes ----------------------------------------------------

CREATE TABLE member_email (                             -- R2
  email VARCHAR(100) NOT NULL,
  uin   CHAR(9)      NOT NULL,
  PRIMARY KEY (email),
  CONSTRAINT fk_member_email_uin FOREIGN KEY (uin) REFERENCES member (uin) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE event_audience (                           -- R8
  event_id INT         NOT NULL,
  audience VARCHAR(60) NOT NULL,
  PRIMARY KEY (event_id, audience),
  CONSTRAINT fk_event_audience_event_id FOREIGN KEY (event_id) REFERENCES event (event_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Many-to-many relationships ------------------------------------------------

CREATE TABLE position_holding (                         -- R11 "holds"
  uin           CHAR(9)    NOT NULL,
  position_id   INT        NOT NULL,
  academic_year CHAR(7)    NOT NULL,                    -- e.g. '2026-27'
  role          VARCHAR(8) NOT NULL,
  PRIMARY KEY (uin, position_id, academic_year),
  CONSTRAINT fk_position_holding_uin FOREIGN KEY (uin) REFERENCES member (uin) ON DELETE CASCADE,
  CONSTRAINT fk_position_holding_position_id FOREIGN KEY (position_id)
    REFERENCES board_position (position_id) ON DELETE RESTRICT,
  CONSTRAINT chk_position_holding_role CHECK (role IN ('chair','co-chair')),
  CONSTRAINT uq_position_holding_role UNIQUE (position_id, academic_year, role)    -- one chair + one co-chair per position per year
) ENGINE=InnoDB;

CREATE TABLE event_position (                           -- R12 "is responsible for"
  event_id    INT NOT NULL,
  position_id INT NOT NULL,
  PRIMARY KEY (event_id, position_id),
  CONSTRAINT fk_event_position_event_id FOREIGN KEY (event_id) REFERENCES event (event_id) ON DELETE CASCADE,
  CONSTRAINT fk_event_position_position_id FOREIGN KEY (position_id)
    REFERENCES board_position (position_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE event_lead (                               -- R13 "helps lead"
  event_id INT     NOT NULL,
  uin      CHAR(9) NOT NULL,
  PRIMARY KEY (event_id, uin),
  CONSTRAINT fk_event_lead_event_id FOREIGN KEY (event_id) REFERENCES event (event_id) ON DELETE CASCADE,
  CONSTRAINT fk_event_lead_uin FOREIGN KEY (uin) REFERENCES member (uin) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE check_in (                                 -- R17 "checks in to"
  uin           CHAR(9)     NOT NULL,
  event_id      INT         NOT NULL,
  check_in_time DATETIME    NOT NULL,
  method        VARCHAR(12) NOT NULL,
  PRIMARY KEY (uin, event_id),
  CONSTRAINT fk_check_in_uin FOREIGN KEY (uin) REFERENCES member (uin) ON DELETE CASCADE,
  CONSTRAINT fk_check_in_event_id FOREIGN KEY (event_id) REFERENCES event (event_id) ON DELETE CASCADE,
  CONSTRAINT chk_check_in_method CHECK (method IN ('SHPE App','Google Form'))
) ENGINE=InnoDB;

CREATE TABLE event_pillar (                             -- R14 "counts toward"
  event_id  INT NOT NULL,
  pillar_id INT NOT NULL,
  PRIMARY KEY (event_id, pillar_id),
  CONSTRAINT fk_event_pillar_event_id FOREIGN KEY (event_id) REFERENCES event (event_id) ON DELETE CASCADE,
  CONSTRAINT fk_event_pillar_pillar_id FOREIGN KEY (pillar_id) REFERENCES pillar (pillar_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE event_objective (                          -- R15 "supports"
  event_id INT     NOT NULL,
  code     CHAR(2) NOT NULL,
  PRIMARY KEY (event_id, code),
  CONSTRAINT fk_event_objective_event_id FOREIGN KEY (event_id) REFERENCES event (event_id) ON DELETE CASCADE,
  CONSTRAINT fk_event_objective_code FOREIGN KEY (code) REFERENCES smart_objective (code) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE event_metric (                             -- R16 "targets"
  event_id     INT           NOT NULL,
  metric_id    INT           NOT NULL,
  target_value DECIMAL(10,2) NOT NULL,
  actual_value DECIMAL(10,2) NULL,
  PRIMARY KEY (event_id, metric_id),
  CONSTRAINT fk_event_metric_event_id FOREIGN KEY (event_id) REFERENCES event (event_id) ON DELETE CASCADE,
  CONSTRAINT fk_event_metric_metric_id FOREIGN KEY (metric_id) REFERENCES metric (metric_id) ON DELETE RESTRICT,
  CONSTRAINT chk_event_metric_target_value CHECK (target_value >= 0),
  CONSTRAINT chk_event_metric_actual_value CHECK (actual_value >= 0)
) ENGINE=InnoDB;

CREATE TABLE cohost (                                   -- R18 "is co-hosted with"
  event_id  INT          NOT NULL,
  org_id    INT          NOT NULL,
  agreement VARCHAR(255) NOT NULL,
  PRIMARY KEY (event_id, org_id),
  CONSTRAINT fk_cohost_event_id FOREIGN KEY (event_id) REFERENCES event (event_id) ON DELETE CASCADE,
  CONSTRAINT fk_cohost_org_id FOREIGN KEY (org_id) REFERENCES organization (org_id) ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE national_registration (                    -- R19 "registers for"
  uin                CHAR(9)      NOT NULL,
  national_event_id  INT          NOT NULL,
  attended           BOOLEAN      NOT NULL DEFAULT FALSE,
  sponsorship_amount DECIMAL(8,2) NOT NULL DEFAULT 0,
  PRIMARY KEY (uin, national_event_id),
  CONSTRAINT fk_national_registration_uin FOREIGN KEY (uin) REFERENCES member (uin) ON DELETE CASCADE,
  CONSTRAINT fk_national_registration_national_event_id FOREIGN KEY (national_event_id)
    REFERENCES national_event (national_event_id) ON DELETE CASCADE,
  CONSTRAINT chk_national_registration_sponsorship_amount CHECK (sponsorship_amount >= 0)
) ENGINE=InnoDB;

-- R11: a member chairs at most one position per academic year. A trigger, not a key: a UNIQUE over a column
-- derived from role would add the dependency (uin, role) -> chair_uin and break 3NF. Rejects with ERROR 1644.

DELIMITER //
CREATE TRIGGER trg_position_holding_one_chair_insert BEFORE INSERT ON position_holding FOR EACH ROW
BEGIN
  IF NEW.role = 'chair' AND EXISTS (SELECT 1 FROM position_holding
      WHERE uin = NEW.uin AND academic_year = NEW.academic_year AND role = 'chair') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'R11: a member chairs at most one position per academic year';
  END IF;
END//

CREATE TRIGGER trg_position_holding_one_chair_update BEFORE UPDATE ON position_holding FOR EACH ROW
BEGIN
  IF NEW.role = 'chair' AND EXISTS (SELECT 1 FROM position_holding
      WHERE uin = NEW.uin AND academic_year = NEW.academic_year AND role = 'chair'
        AND (uin, position_id, academic_year) <> (OLD.uin, OLD.position_id, OLD.academic_year)) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'R11: a member chairs at most one position per academic year';
  END IF;
END//
DELIMITER ;
