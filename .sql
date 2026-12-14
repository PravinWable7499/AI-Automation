-- 1. Users table
CREATE TABLE IF NOT EXISTS users (
    user_id SERIAL PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. User onboarding table
CREATE TABLE IF NOT EXISTS user_onboarding (
    onboarding_id SERIAL PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    wakeup_time TIME NOT NULL,
    end_day_time TIME NOT NULL,
    target VARCHAR(120) NOT NULL,
    first_habit VARCHAR(150) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_user_onboarding_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
);

-- 3. HabitPlans table
CREATE TABLE IF NOT EXISTS habit_plans (
    plan_id SERIAL PRIMARY KEY,
    user_id INT NOT NULL,
    habit_name VARCHAR(150) NOT NULL,
    habit_time VARCHAR(50) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_habit_plans_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
);

-- 4. Habits table (matches shift filtering & habit creation flow)
CREATE TABLE IF NOT EXISTS habits (
    habit_id SERIAL PRIMARY KEY,
    user_id INT NOT NULL,
    habit_name VARCHAR(150) NOT NULL,
    habit_type VARCHAR(30) NOT NULL DEFAULT 'regular',
    shift VARCHAR(20) NOT NULL DEFAULT 'ALL',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_habits_users FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON DELETE CASCADE
);


SELECT user_id, full_name, email, created_at FROM users ORDER BY user_id DESC;

DELETE FROM habits WHERE LOWER(habit_name) = 'walking';