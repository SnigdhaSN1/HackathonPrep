SAMPLES = [
    {
        "name": "Top five employees by salary",
        "dialect": "Oracle",
        "sql": """
SELECT id, name, NVL(salary, 0) AS salary
FROM (
    SELECT id, name, salary
    FROM employees
    ORDER BY NVL(salary, 0) DESC
)
WHERE ROWNUM <= 5
""".strip(),
    },
    {
        "name": "Departments with employees",
        "dialect": "Oracle",
        "sql": """
SELECT d.name AS department, e.name AS employee,
       TO_CHAR(e.hire_date, 'YYYY-MM-DD') AS hire_date
FROM departments d, employees e
WHERE d.id = e.dept_id(+)
""".strip(),
    },
    {
        "name": "Recent hires by department",
        "dialect": "Oracle",
        "sql": """
SELECT id, name,
       DECODE(dept_id, 10, 'Engineering', 20, 'Sales', 'Other') AS department,
       TO_CHAR(hire_date, 'YYYY-MM-DD') AS hire_date
FROM employees
WHERE hire_date >= ADD_MONTHS(SYSDATE, -12)
""".strip(),
    },
    {
        "name": "Top three earners per department",
        "dialect": "Teradata",
        "sql": """
SEL id, name, dept_id, salary
FROM employees
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY dept_id
    ORDER BY salary DESC
) <= 3
""".strip(),
    },
    {
        "name": "Employees hired in the last year",
        "dialect": "Teradata",
        "sql": """
SEL e.id, e.name, d.name AS department, e.hire_date
FROM employees AS e
LEFT JOIN departments AS d ON e.dept_id = d.id
WHERE e.hire_date >= CURRENT_DATE - INTERVAL '1' YEAR
""".strip(),
    },
]
