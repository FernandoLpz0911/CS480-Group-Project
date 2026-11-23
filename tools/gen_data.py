#!/usr/bin/env python3
"""Write data.sql (sample data for shpe_cmt). Deterministic: identical output on every run.

    python3 tools/gen_data.py data.sql      (any shell)
    python3 tools/gen_data.py > data.sql    (bash only: Windows PowerShell's > saves UTF-16, which MySQL rejects)

Pillar names, board position titles and SMART objective texts are the chapter's real ones (CMT spreadsheet).
Everything about people, organizations and places is made up: names, UINs (650000001+), emails, phones (312-555-01xx).
"""
import random
import sys
import unicodedata
from datetime import date, datetime, time, timedelta
from decimal import Decimal

CUTOFF = date(2026, 11, 20)  # events before this date have happened

PILLARS = ['Academic Development', 'Professional Development', 'Leadership Development',
           'Chapter Development', 'Outreach & Community Service', 'Student/Professional Chapter Interaction']
ACADEMIC, PROFESSIONAL, LEADERSHIP, CHAPTER, COMMUNITY, STUDENT_PRO = range(1, 7)

# CMT chapter_schedule tab, verbatim. One goal type each (R5): the goal the text names, else the first goal the CMT lists it under.
OBJECTIVES = [
    ('O1', 'Increase engagement across all social media platforms, including Tik Tok, Instagram, Linkedin, and Discord '
           'by 10% to expand reach and improve chapter visibility to audiences on and off campus.', 'recruitment'),
    ('O2', "Develop a strong focus on Chapter's community outreach, through increasing the number of outreach events "
           'by 5% and the launch of atleast 1 new SHPE JR Chapter.', 'recruitment'),
    ('O3', 'Involve atleast 40 members in SHPE committees to improve retention rates of the chapter while '
           'simultaneously providing leadership and technical experience to newer members.', 'retention'),
    ('O5', 'Increase the amount of members involved in research by 5% through collaboration with student '
           'organizations, university groups, and SHPE chapters to host events providing research experience and '
           'opportunities to students.', 'retention'),
    ('O6', 'Ensure that atleast 40 members end the academic year with an internship, full time, or co-op opportunity '
           'through thorough preparation for the SHPE National Convention and professional development events and '
           'initiatives.', 'post-graduation'),
]

METRICS = [('Attendance', 'people'), ('Companies present', 'companies'), ('Funds raised', 'dollars'),
           ('Volunteer hours', 'hours'), ('Members recruited', 'people'), ('Social media reach', 'accounts')]
ATTENDANCE, COMPANIES, FUNDS, VOL_HOURS, RECRUITED, REACH = range(1, 7)

# CMT exec_info tab, in sheet order; position_id = list index + 1.
TITLES = ['President', 'External Vice President', 'Internal Vice President', 'Treasurer', 'Secretary',
          'Executive Advisor', 'Public Relations', 'Communications', 'SHPEtinas', 'LeaderSHPE', 'MentorSHPE',
          'Activities', 'Technical Team', 'Outreach', 'Fundraising', 'Academics', 'Historian', 'Webmaster',
          'MemberSHPE', 'Graduate Ambassador', 'SHPE JR']
(PRES, EVP, IVP, TREAS, SEC, ADVISOR, PR, COMMS, SHPETINAS, LEADERSHPE, MENTORSHPE, ACTIVITIES, TECH, OUTREACH,
 FUNDRAISING, ACADEMICS, HISTORIAN, WEBMASTER, MEMBERSHPE, GRAD, SHPEJR) = range(1, 22)

MEMBERS = [  # uin = 650000000 + position in this list (1-based)
    ('Ana', 'Reyes'), ('Luis', 'Ortega'), ('Sofia', 'Medina'), ('Diego', 'Ramos'), ('Valentina', 'Castillo'),
    ('Carlos', 'Morales'), ('Camila', 'Herrera'), ('Javier', 'Vargas'), ('Isabel', 'Navarro'), ('Miguel', 'Delgado'),
    ('Lucia', 'Romero'), ('Mariana', 'Aguilar'), ('Ricardo', 'Mendoza'), ('Daniela', 'Fuentes'), ('Gabriela', 'Rios'),
    ('Rafael', 'Guerrero'), ('Paola', 'Salazar'), ('Oscar', 'Cabrera'), ('Natalia', 'Espinoza'), ('Hector', 'Molina'),
    ('Elena', 'Peña'), ('Kevin', "O'Brien"), ('Priya', 'Patel'), ('Wei', 'Chen'), ('Maya', 'Kowalski'),
    ('Ethan', 'Wright'), ('Grace', 'Kim'), ('Samuel', 'Okafor'), ('Leticia', 'Ibarra'), ('Tomas', 'Zamora'),
    ('Rosa', 'Acosta'), ('Marco', 'Becerra'), ('Fatima', 'Haddad'), ('Bryan', 'Cortez'), ('Karla', 'Duarte'),
    ('Joel', 'Escobar'), ('Ximena', 'Figueroa'), ('Ivan', 'Gallegos'), ('Yesenia', 'Juarez'), ('Raul', 'Lara'),
    ('Monica', 'Maldonado'), ('Edgar', 'Nava'), ('Carmen', 'Ochoa'), ('Nicolas', 'Pacheco'), ('Patricia', 'Quintero'),
    ('Sergio', 'Rangel'), ('Andrea', 'Sandoval'), ('Pablo', 'Trujillo'), ('Liliana', 'Uribe'), ('Victor', 'Valdez'),
    ('Renata', 'Villarreal'), ('Julia', 'Silva'), ('Omar', 'Rocha'), ('Teresa', 'Campos'), ('Adriana', 'Ponce'),
    ('Brenda', 'Solis'), ('Emmanuel', 'Torres'), ('Jazmin', 'Ruiz'), ('Alan', 'Estrada'), ('Noemi', 'Cruz'),
]
ACTIVE = 54  # members 55-60 never check in or register (R23 needs members with no check-ins)

ORGS = [
    ('Northline Engineering', 'company'), ('Lakeview Analytics', 'company'), ('Prairie Circuit Works', 'company'),
    ('Summit Structural Group', 'company'), ('BlueRiver Software', 'company'), ('Ironbridge Manufacturing', 'company'),
    ('Keystone Energy Systems', 'company'), ('Harbor Point Aerospace', 'company'),
    ('Clearwater Environmental', 'company'), ('Midway Logistics Labs', 'company'),
    ('Lakeshore Robotics Club', 'student org'), ('Campus Coders Collective', 'student org'),
    ('Undergraduate Research Circle', 'student org'), ('First-Gen Engineers Association', 'student org'),
    ('Biomedical Makers Guild', 'student org'), ('Sustainable Design Society', 'student org'),
    ('Riverside SHPE Chapter', 'SHPE chapter'), ('Northshore SHPE Chapter', 'SHPE chapter'),
    ('Prairie State SHPE Chapter', 'SHPE chapter'), ('Lakefront SHPE Professional Chapter', 'SHPE chapter'),
]

NATIONAL_EVENTS = [  # (name, year, location, registrations); places are placeholders, as in D2
    ('National Convention', 2025, 'City C', 14), ('NILA', 2025, 'City D', 6),
    ('National Convention', 2026, 'City A', 18), ('NILA', 2026, 'City E', 6),
    ('National Convention', 2027, 'City F', 10), ('NILA', 2027, 'City B', 6),
]

# (date, name, location, planned budget, positions (first = main organizer's), pillars, objectives,
#  {metric: target}, audiences, {org_id: co-host agreement}); event_id = list index + 1
EVENTS = [
    # Fall 2025
    (date(2025, 9, 4), 'Welcome Back General Body Meeting', 'Student Center East 302', 200, [PRES, IVP], [CHAPTER],
     ['O3', 'O1'], {ATTENDANCE: 60, RECRUITED: 15}, ['all members', 'freshmen'], {}),
    (date(2025, 9, 11), 'Resume Workshop', 'Engineering Research Facility 1043', 50, [EVP], [PROFESSIONAL],
     ['O6'], {ATTENDANCE: 30}, ['freshmen', 'transfer students'], {1: 'speaker provided'}),
    (date(2025, 9, 18), 'Fall Social Night', 'Quad', 300, [ACTIVITIES], [CHAPTER],
     [], {ATTENDANCE: 50}, ['all members'], {}),
    (date(2025, 9, 25), 'Career Fair Prep Night', 'Lecture Center C3', 300, [PRES, EVP], [ACADEMIC, PROFESSIONAL],
     ['O6'], {ATTENDANCE: 60, COMPANIES: 5}, ['juniors and seniors'], {2: 'speaker provided'}),
    (date(2025, 10, 4), 'Fall Volunteer Day', 'Pilsen Community Garden', 0, [OUTREACH], [COMMUNITY],
     ['O2'], {ATTENDANCE: 15, VOL_HOURS: 45}, ['all members'], {}),
    (date(2025, 10, 9), 'SHPEtinas Coffee Chat', 'Daley Library 1-470', 80, [SHPETINAS], [LEADERSHIP, CHAPTER],
     ['O3'], {ATTENDANCE: 20}, ['women in STEM'], {}),
    (date(2025, 10, 16), 'Python for Engineers Workshop', 'Engineering Research Facility 1043', 60, [TECH], [ACADEMIC],
     ['O3', 'O5'], {ATTENDANCE: 25}, ['freshmen', 'sophomores'], {12: 'shared promotion'}),
    (date(2025, 10, 23), 'Día de Ciencias', 'Partner high school in Pilsen', 250, [OUTREACH, SHPEJR],
     [COMMUNITY, ACADEMIC], ['O2'], {ATTENDANCE: 40, VOL_HOURS: 60}, ['K-12 students'], {17: 'shared costs'}),
    (date(2025, 10, 30), 'Halloween Lotería Night', 'Student Center West Ballroom', 200, [ACTIVITIES, FUNDRAISING],
     [CHAPTER], [], {ATTENDANCE: 45, FUNDS: 300}, ['all members'], {}),
    (date(2025, 11, 6), 'Company Info Session', 'Lecture Center C3', 0, [EVP], [PROFESSIONAL],
     ['O6'], {ATTENDANCE: 35, COMPANIES: 1}, ['juniors and seniors'], {3: 'speaker provided'}),
    (date(2025, 11, 13), 'National Convention Recap', 'Student Center East 302', 100, [PRES], [CHAPTER, PROFESSIONAL],
     ['O6'], {ATTENDANCE: 40}, ['all members'], {}),
    (date(2025, 11, 20), 'Professionals Mixer', 'Engineering Innovation Building', 400, [EVP, ADVISOR],
     [STUDENT_PRO, PROFESSIONAL], ['O6'], {ATTENDANCE: 50, COMPANIES: 4}, ['all members', 'professionals'],
     {20: 'shared costs'}),
    (date(2025, 12, 4), 'Finals Study Night', 'Daley Library 1-470', 120, [MENTORSHPE], [ACADEMIC],
     ['O3'], {ATTENDANCE: 30}, ['all members'], {}),
    # Spring 2026
    (date(2026, 1, 22), 'Spring Kickoff General Body Meeting', 'Student Center East 302', 200, [PRES, IVP],
     [CHAPTER, LEADERSHIP], ['O3', 'O1'], {ATTENDANCE: 55, RECRUITED: 10}, ['all members'], {}),
    (date(2026, 1, 29), 'LinkedIn Headshot Day', 'Science and Engineering Offices Atrium', 150, [PR, COMMS],
     [PROFESSIONAL], ['O1', 'O6'], {ATTENDANCE: 40, REACH: 800}, ['all members'], {}),
    (date(2026, 2, 5), 'Leadership Workshop: Running a Committee', 'Lecture Center C3', 75, [LEADERSHPE], [LEADERSHIP],
     ['O3'], {ATTENDANCE: 25}, ['board members', 'freshmen'], {}),
    (date(2026, 2, 12), "Valentine's Bake Sale", 'Student Center East Lobby', 60, [FUNDRAISING], [CHAPTER],
     [], {FUNDS: 400}, ['all members'], {}),
    (date(2026, 2, 19), 'Undergraduate Research Panel', 'Engineering Research Facility 1043', 100, [IVP, TECH],
     [ACADEMIC], ['O5'], {ATTENDANCE: 35}, ['sophomores', 'juniors and seniors'], {13: 'speakers provided'}),
    (date(2026, 2, 26), 'Mock Interview Night', 'Engineering Innovation Building', 250, [EVP],
     [PROFESSIONAL, STUDENT_PRO], ['O6'], {ATTENDANCE: 30, COMPANIES: 6}, ['juniors and seniors'],
     {3: 'interviewers provided', 4: 'interviewers provided'}),
    (date(2026, 3, 5), 'Engineers Week Trivia', 'Student Center West Ballroom', 180, [ACTIVITIES], [CHAPTER],
     ['O3'], {ATTENDANCE: 60}, ['all members'], {11: 'shared costs'}),
    (date(2026, 3, 14), 'STEM Saturday', 'Partner middle school', 150, [OUTREACH], [COMMUNITY, ACADEMIC],
     ['O2'], {ATTENDANCE: 30, VOL_HOURS: 40}, ['K-12 students'], {18: 'shared volunteers'}),
    (date(2026, 3, 26), 'Alumni & Professionals Panel', 'Lecture Center C3', 200, [EVP, ADVISOR], [STUDENT_PRO],
     ['O6'], {ATTENDANCE: 45}, ['juniors and seniors', 'graduate students'], {20: 'speakers provided'}),
    (date(2026, 4, 9), 'Arduino Build Night', 'Engineering Research Facility 1043', 300, [TECH], [ACADEMIC, LEADERSHIP],
     ['O3', 'O5'], {ATTENDANCE: 25}, ['freshmen', 'sophomores'], {12: 'shared promotion', 5: 'kits donated'}),
    (date(2026, 4, 16), 'Region 6 Chapter Exchange', 'Online (Zoom)', 0, [PRES, ADVISOR], [LEADERSHIP, CHAPTER],
     ['O3'], {ATTENDANCE: 20}, ['board members'], {17: 'joint agenda', 18: 'joint agenda'}),
    (date(2026, 4, 23), 'Spring Fundraiser Raffle', 'Student Center East Lobby', 100, [FUNDRAISING, TREAS], [CHAPTER],
     [], {FUNDS: 800}, ['all members'], {}),
    (date(2026, 4, 30), 'End of Year Banquet', 'Student Center West Ballroom', 1200, [PRES, ACTIVITIES],
     [CHAPTER, STUDENT_PRO], ['O3', 'O6'], {ATTENDANCE: 80}, ['all members', 'professionals'], {6: 'sponsorship'}),
    # Fall 2026: Leadership Development gets exactly one event and Student/Professional Chapter Interaction none (R21)
    (date(2026, 8, 27), 'Welcome Back General Body Meeting', 'Student Center East 302', 200, [PRES, MEMBERSHPE],
     [CHAPTER], ['O3', 'O1'], {ATTENDANCE: 70, RECRUITED: 20}, ['all members', 'freshmen', 'transfer students'], {}),
    (date(2026, 9, 3), 'Welcome Back BBQ', 'Quad', 350, [ACTIVITIES], [CHAPTER],
     [], {ATTENDANCE: 80}, ['all members'], {}),
    (date(2026, 9, 10), 'Resume Workshop', 'Engineering Research Facility 1043', 50, [EVP, ACADEMICS], [PROFESSIONAL],
     ['O6'], {ATTENDANCE: 30}, ['freshmen', 'transfer students'], {1: 'speaker provided'}),
    (date(2026, 9, 17), 'LeaderSHPE Kickoff', 'Student Center East 302', 120, [LEADERSHPE, MENTORSHPE], [LEADERSHIP],
     ['O3'], {ATTENDANCE: 40, RECRUITED: 12}, ['freshmen', 'transfer students'], {}),
    (date(2026, 9, 24), 'Python Bootcamp', 'Engineering Research Facility 1043', 80, [TECH, ACADEMICS], [ACADEMIC],
     ['O3', 'O5'], {ATTENDANCE: 30}, ['freshmen', 'sophomores'], {12: 'shared promotion'}),
    (date(2026, 10, 8), 'Career Fair Prep Night', 'Lecture Center C3', 300, [PRES, EVP], [ACADEMIC, PROFESSIONAL],
     ['O6'], {ATTENDANCE: 60, COMPANIES: 5}, ['juniors and seniors'], {1: 'speaker provided'}),
    (date(2026, 10, 15), 'SHPEtinas Panel: Women in Industry', 'Science and Engineering Offices Atrium', 150,
     [SHPETINAS], [PROFESSIONAL, CHAPTER], ['O6'], {ATTENDANCE: 35}, ['women in STEM'], {7: 'speakers provided'}),
    (date(2026, 10, 24), 'Fall Volunteer Day', 'Pilsen Community Garden', 0, [OUTREACH], [COMMUNITY],
     ['O2'], {ATTENDANCE: 15, VOL_HOURS: 45}, ['all members'], {}),
    (date(2026, 10, 29), 'Pan Dulce Fundraiser', 'Student Center East Lobby', 80, [FUNDRAISING], [CHAPTER],
     [], {FUNDS: 500}, ['all members'], {}),
    (date(2026, 11, 5), 'Convention Send-off Meeting', 'Student Center East 302', 100, [PRES, GRAD], [PROFESSIONAL],
     ['O6'], {ATTENDANCE: 35}, ['all members'], {}),
    (date(2026, 11, 12), 'STEM Night at Partner High School', 'Partner high school in Pilsen', 200, [SHPEJR, OUTREACH],
     [COMMUNITY, ACADEMIC], ['O2', 'O1'], {ATTENDANCE: 40, VOL_HOURS: 50}, ['K-12 students'],
     {19: 'shared volunteers'}),
    (date(2026, 11, 18), 'Grad School Q&A', 'Online (Zoom)', 0, [GRAD], [ACADEMIC],
     ['O5', 'O6'], {ATTENDANCE: 25}, ['juniors and seniors', 'graduate students'], {13: 'speakers provided'}),
    (date(2026, 12, 3), 'Tech Talk', 'Lecture Center C3', 150, [EVP, TECH], [ACADEMIC],
     [], {COMPANIES: 1}, [], {1: 'shared costs', 11: 'shared promotion'}),
    (date(2026, 12, 10), 'Finals Study Night', 'Daley Library 1-470', 120, [ACADEMICS, MENTORSHPE], [ACADEMIC],
     ['O3'], {ATTENDANCE: 30}, ['all members'], {}),
]
COMPLETED = {22, 32, 36, 38}  # past, done, never closed out (R20)
FORGOTTEN = {35}              # past, status never moved off 'planned' (R20)
# Activities' events always run over budget, so R24 has a position over budget overall.

SUMMARY_NOTES = ['Members asked for a follow-up session.', 'Good mix of new and returning members.',
                 'Ran on schedule and stayed within the room booking.',
                 'Several first-time attendees joined the Discord afterward.',
                 'Feedback form average was 4.5 out of 5.', 'Turnout dipped because of midterms the same week.']
LESSONS = ['Book the room at least two weeks ahead.', 'Post the flyer a week before, not the day of.',
           "Don't schedule against midterms.", 'Order about 20% less food; there were leftovers.',
           'Ask the co-host to confirm speakers in writing.', 'Open check-in 15 minutes early; the line backed up.',
           'Promote in class group chats; it brought new faces.',
           'Keep a volunteer sign-up sheet so every shift is covered.']


def sql_str(value):
    """One SQL literal: NULL for None, numbers as-is, everything else quoted with ' and \\ doubled."""
    if value is None:
        return 'NULL'
    if isinstance(value, bool):
        return 'TRUE' if value else 'FALSE'
    if isinstance(value, (int, Decimal)):
        return str(value)
    return "'" + str(value).replace('\\', '\\\\').replace("'", "''") + "'"


assert sql_str("O'Brien") == "'O''Brien'" and sql_str('a\\b') == "'a\\\\b'" and sql_str(None) == 'NULL'


def insert(table, columns, rows):
    print(f"INSERT INTO {table} ({', '.join(columns)}) VALUES")
    print(',\n'.join('  (' + ', '.join(sql_str(v) for v in row) + ')' for row in rows) + ';\n')


def uin(n):
    return str(650000000 + n)


def letters(s):
    """Lower-case ASCII letters only: 'Peña' -> 'pena', "O'Brien" -> 'obrien'."""
    return ''.join(c for c in unicodedata.normalize('NFKD', s) if c.isascii() and c.isalpha()).lower()


def academic_year(d):
    start = d.year if d.month >= 8 else d.year - 1
    return f'{start}-{(start + 1) % 100:02d}'


def money(x):
    return Decimal(f'{x:.2f}')


def main():
    random.seed(480)
    print('USE shpe_cmt;')
    print('SET NAMES utf8mb4;')
    print('-- Generated by tools/gen_data.py; do not edit by hand. Regenerate: python3 tools/gen_data.py data.sql\n')

    insert('member', ['uin', 'first_name', 'last_name', 'phone', 'shpe_national_id'],
           [(uin(i), first, last, f'312-555-01{i:02d}', f'N{1000 + i}' if random.random() < 0.7 else None)
            for i, (first, last) in enumerate(MEMBERS, 1)])
    emails = []
    for i, (first, last) in enumerate(MEMBERS, 1):
        emails.append((f'{letters(first)[0]}{letters(last)[:4]}{i}@uic.edu', uin(i)))
        if i % 3 == 0:  # a third also keep a personal address (R2)
            emails.append((f'{letters(first)}.{letters(last)}@example.com', uin(i)))
    insert('member_email', ['email', 'uin'], emails)

    insert('board_position', ['position_id', 'title', 'position_email'],
           [(p, t, t.lower().replace(' ', '') + '@example.org') for p, t in enumerate(TITLES, 1)])
    # 2026-27: member n chairs position n; six positions also have a co-chair, as in the CMT;
    # members 3 and 7 co-chair a second position (R11, interview Q19). 2025-26 had a smaller board.
    holdings = [(uin(p), p, '2026-27', 'chair') for p in range(1, 22)]
    holdings += [(uin(m), p, '2026-27', 'co-chair')
                 for p, m in [(ADVISOR, 22), (COMMS, 23), (MENTORSHPE, 24), (TECH, 25), (OUTREACH, 3), (SHPEJR, 7)]]
    holdings += [(uin(25 + p), p, '2025-26', 'chair') for p in range(1, 16)]
    holdings += [(uin(m), p, '2025-26', 'co-chair') for p, m in [(COMMS, 41), (TECH, 42), (OUTREACH, 2)]]
    insert('position_holding', ['uin', 'position_id', 'academic_year', 'role'], holdings)
    chair = {(p, y): u for u, p, y, r in holdings if r == 'chair'}

    insert('pillar', ['pillar_id', 'name'], list(enumerate(PILLARS, 1)))
    insert('smart_objective', ['code', 'description', 'goal_type'], OBJECTIVES)
    insert('metric', ['metric_id', 'name', 'unit'], [(m, n, u) for m, (n, u) in enumerate(METRICS, 1)])
    insert('organization', ['org_id', 'name', 'org_type'], [(o, n, t) for o, (n, t) in enumerate(ORGS, 1)])
    insert('national_event', ['national_event_id', 'name', 'event_year', 'location'],
           [(n, name, year, loc) for n, (name, year, loc, _) in enumerate(NATIONAL_EVENTS, 1)])

    events, audiences, positions, leads, check_ins, pillars, objectives, metrics, cohosts = ([] for _ in range(9))
    for e, (d, name, loc, budget, pos, pil, obj, targets, aud, hosts) in enumerate(EVENTS, 1):
        year = academic_year(d)
        main_organizer = chair[(pos[0], year)]
        attendees = sorted(random.sample(range(1, ACTIVE + 1), random.randint(10, 22))) if d < CUTOFF else []
        start = datetime.combine(d, time(10 if d.weekday() >= 5 else 18))
        for m in attendees:
            check_ins.append((uin(m), e, start + timedelta(minutes=random.randint(-10, 45)),
                              'SHPE App' if random.random() < 0.7 else 'Google Form'))

        status, final_cost, summary, lessons = 'planned', None, None, None
        if d < CUTOFF and e in COMPLETED:
            status = 'completed'
        elif d < CUTOFF and e not in FORGOTTEN:
            status = 'closed out'
            final_cost = money(budget * (random.uniform(1.15, 1.45) if ACTIVITIES in pos else random.uniform(0.7, 1.08)))
            summary = f'{len(attendees)} members checked in. {random.choice(SUMMARY_NOTES)}'
            lessons = random.choice(LESSONS)
        events.append((e, name, d, loc, f"{name}, hosted by SHPE UIC for {', '.join(aud) or 'everyone'}.",
                       money(budget), status, final_cost, summary, lessons, main_organizer))

        audiences += [(e, a) for a in aud]
        positions += [(e, p) for p in pos]
        board = sorted({u for u, _, y, _ in holdings if y == year} - {main_organizer})
        leads += [(e, u) for u in sorted(random.sample(board, random.choice([0, 1, 1, 2, 2])))]
        pillars += [(e, p) for p in pil]
        objectives += [(e, o) for o in obj]
        targets = dict(targets)
        if REACH not in targets and random.random() < 0.6:
            targets[REACH] = random.choice([300, 500, 800, 1000])
        for m, target in targets.items():
            actual = round(target * random.uniform(0.6, 1.3)) if status == 'closed out' else None
            if actual is not None and m == ATTENDANCE:
                actual = max(actual, len(attendees))  # everyone who checked in attended
            metrics.append((e, m, target, actual))
        cohosts += [(e, o, agreement) for o, agreement in hosts.items()]

    insert('event', ['event_id', 'name', 'event_date', 'location', 'description', 'planned_budget', 'status',
                     'final_cost', 'summary', 'lessons_learned', 'main_organizer_uin'], events)
    insert('event_audience', ['event_id', 'audience'], audiences)
    insert('event_position', ['event_id', 'position_id'], positions)
    insert('event_lead', ['event_id', 'uin'], leads)
    insert('check_in', ['uin', 'event_id', 'check_in_time', 'method'], check_ins)
    insert('event_pillar', ['event_id', 'pillar_id'], pillars)
    insert('event_objective', ['event_id', 'code'], objectives)
    insert('event_metric', ['event_id', 'metric_id', 'target_value', 'actual_value'], metrics)
    insert('cohost', ['event_id', 'org_id', 'agreement'], cohosts)

    registrations = []
    for n, (_, year, _, count) in enumerate(NATIONAL_EVENTS, 1):
        for m in sorted(random.sample(range(1, ACTIVE + 1), count)):
            attended = year <= 2026 and random.random() < 0.85  # 2027 events haven't happened
            registrations.append((uin(m), n, attended, Decimal(random.choice([0, 0, 100, 150, 250, 300, 500]))))
    insert('national_registration', ['uin', 'national_event_id', 'attended', 'sponsorship_amount'], registrations)


if __name__ == '__main__':
    if len(sys.argv) > 1:  # write the file ourselves, so no shell redirection can re-encode it
        with open(sys.argv[1], 'w', encoding='utf-8', newline='\n') as sys.stdout:
            main()
    else:
        sys.stdout.reconfigure(encoding='utf-8', newline='\n')  # Windows would otherwise write cp1252 and CRLF
        main()
