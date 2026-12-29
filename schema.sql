
CREATE DATABASE IF NOT EXISTS fitlife
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE fitlife;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(190) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('user','admin') NOT NULL DEFAULT 'user',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS profiles (
    user_id INT PRIMARY KEY,
    height_cm DECIMAL(5,2),
    weight_kg DECIMAL(5,2),
    age INT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_profile_user
        FOREIGN KEY(user_id) REFERENCES users(id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS workouts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(140) NOT NULL,
    category VARCHAR(60) NOT NULL,
    duration INT NOT NULL DEFAULT 30,
    level VARCHAR(30) NOT NULL DEFAULT 'Beginner',
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_workouts (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    workout_id INT NOT NULL,
    completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY unique_user_workout (user_id, workout_id),
    FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY(workout_id) REFERENCES workouts(id) ON DELETE CASCADE
);


USE fitlife;

CREATE TABLE IF NOT EXISTS feedback (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    rating INT NOT NULL,
    message TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    INDEX idx_feedback_user (user_id),

    CONSTRAINT fk_feedback_user
        FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE
);

INSERT INTO workouts(title, category, duration, level, description)
SELECT 'Full Body Foundation', 'Strength', 35, 'Beginner',
'A balanced session with squats, push-ups, rows and core work.'
WHERE NOT EXISTS (
    SELECT 1 FROM workouts WHERE title='Full Body Foundation'
);

INSERT INTO workouts(title, category, duration, level, description)
SELECT 'Cardio Burn', 'Cardio', 25, 'Intermediate',
'Intervals of brisk movement to build cardiovascular endurance.'
WHERE NOT EXISTS (
    SELECT 1 FROM workouts WHERE title='Cardio Burn'
);

INSERT INTO workouts(title, category, duration, level, description)
SELECT 'Mobility & Stretch', 'Recovery', 20, 'Beginner',
'Gentle mobility work for hips, shoulders, back and ankles.'
WHERE NOT EXISTS (
    SELECT 1 FROM workouts WHERE title='Mobility & Stretch'
);

INSERT INTO workouts(title, category, duration, level, description)
SELECT 'Core Strength', 'Strength', 30, 'Intermediate',
'A controlled core routine focused on stability and posture.'
WHERE NOT EXISTS (
    SELECT 1 FROM workouts WHERE title='Core Strength'
);
SHOW TABLES;
SELECT * FROM workouts;
DESCRIBE feedback;
SHOW CREATE TABLE feedback;

USE fitlife;

SELECT id, name, email, role, is_active
FROM users;

USE fitlife;

UPDATE users
SET role = 'admin'
WHERE email = 'vaishnavirakhonde2@gmail.com';

SELECT id, name, email, role
FROM users
WHERE email = 'vaishnavirakhonde2@gmail.com';

USE fitlife;

CREATE TABLE IF NOT EXISTS workout_plans (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(150) NOT NULL,
    category VARCHAR(50) NOT NULL,
    workout_date DATE NOT NULL,
    workout_time TIME NOT NULL,
    duration INT NOT NULL,
    notes VARCHAR(1000),
    status ENUM('Pending', 'Completed') DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_workout_plan_user
        FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE,

    INDEX idx_plan_user_date (user_id, workout_date)
);

USE fitlife;

CREATE TABLE IF NOT EXISTS weekly_plans (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    day_of_week ENUM(
        'Monday',
        'Tuesday',
        'Wednesday',
        'Thursday',
        'Friday',
        'Saturday',
        'Sunday'
    ) NOT NULL,
    workout_title VARCHAR(150) NOT NULL,
    category VARCHAR(100),
    workout_time TIME,
    duration INT DEFAULT 30,
    notes TEXT,
    status ENUM('Planned', 'Completed') DEFAULT 'Planned',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE
);
SHOW TABLES;
DESCRIBE weekly_plans;


USE fitlife;

CREATE TABLE IF NOT EXISTS nutrition_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    meal_type ENUM(
        'Breakfast',
        'Lunch',
        'Dinner',
        'Snacks'
    ) NOT NULL,
    food_name VARCHAR(150) NOT NULL,
    calories INT NOT NULL DEFAULT 0,
    protein DECIMAL(7,2) DEFAULT 0,
    carbohydrates DECIMAL(7,2) DEFAULT 0,
    fats DECIMAL(7,2) DEFAULT 0,
    meal_date DATE NOT NULL,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_nutrition_user
        FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE
);

USE fitlife;

CREATE TABLE IF NOT EXISTS bmi_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    height_cm DECIMAL(5,2) NOT NULL,
    weight_kg DECIMAL(5,2) NOT NULL,
    bmi DECIMAL(5,2) NOT NULL,
    category VARCHAR(30) NOT NULL,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);


USE fitlife;

CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(150) NOT NULL,
    message TEXT NOT NULL,
    notification_type VARCHAR(50) DEFAULT 'General',
    is_read TINYINT(1) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)
        REFERENCES users(id)
        ON DELETE CASCADE
);
USE fitlife;

INSERT INTO notifications
(user_id, title, message, notification_type)
VALUES
(1, 'Workout Reminder',
 'Time to complete your scheduled workout today!',
 'Workout'),

(1, 'Weekly Plan Updated',
 'Your weekly fitness plan is ready. Check your schedule.',
 'Plan'),

(1, 'Nutrition Reminder',
 'Remember to maintain a balanced diet and track your meals.',
 'Nutrition');

USE fitlife;

SELECT id, name, email, role
FROM users;

USE fitlife;

INSERT INTO notifications
(user_id, title, message, notification_type)
VALUES
(6, 'Workout Reminder',
 'Time to complete your scheduled workout today!',
 'Workout'),

(6, 'Weekly Plan Updated',
 'Your weekly fitness plan is ready. Check your schedule.',
 'Plan'),

(6, 'Nutrition Reminder',
 'Remember to maintain a balanced diet and track your meals.',
 'Nutrition');

USE fitlife;

CREATE TABLE IF NOT EXISTS push_subscriptions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    endpoint TEXT NOT NULL,
    p256dh_key VARCHAR(255) NOT NULL,
    auth_key VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (user_id)
    REFERENCES users(id)
    ON DELETE CASCADE
);








