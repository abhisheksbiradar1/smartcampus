CREATE DATABASE IF NOT EXISTS smartcampus
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smartcampus;

CREATE TABLE departments (
    department_id   INT AUTO_INCREMENT PRIMARY KEY,
    department_name VARCHAR(100) NOT NULL UNIQUE,
    description     VARCHAR(255) NULL,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE users (
    user_id       INT AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(120) NOT NULL,
    email         VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('student', 'staff', 'admin') NOT NULL DEFAULT 'student',
    department_id INT NULL,
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE complaints (
    complaint_id          INT AUTO_INCREMENT PRIMARY KEY,
    ticket_code           VARCHAR(30) NOT NULL UNIQUE,
    user_id               INT NOT NULL,
    department_id         INT NULL,
    title                 VARCHAR(200) NOT NULL,
    description           TEXT NOT NULL,
    category              ENUM('Electrical','Internet/Wi-Fi','Classroom','Laboratory','Water supply','Washroom','Cleaning','Other') NOT NULL DEFAULT 'Other',
    priority              ENUM('Low','Medium','High','Critical') NOT NULL DEFAULT 'Medium',
    status                ENUM('Submitted','Under Review','Assigned','In Progress','Resolved','Closed','Reopened') NOT NULL DEFAULT 'Submitted',
    building              VARCHAR(100) NOT NULL,
    floor                 VARCHAR(40) NOT NULL,
    location_detail       VARCHAR(150) NOT NULL,
    ai_predicted_category VARCHAR(50) NULL,
    ai_predicted_priority VARCHAR(20) NULL,
    ai_confidence         FLOAT NULL,
    is_duplicate_of       INT NULL,
    due_at                DATETIME NULL,
    created_at            DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at            DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    resolved_at           DATETIME NULL,
    closed_at             DATETIME NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE SET NULL,
    FOREIGN KEY (is_duplicate_of) REFERENCES complaints(complaint_id) ON DELETE SET NULL
) ENGINE=InnoDB;

CREATE TABLE assignments (
    assignment_id    INT AUTO_INCREMENT PRIMARY KEY,
    complaint_id     INT NOT NULL,
    department_id    INT NOT NULL,
    staff_id         INT NULL,
    assigned_by      INT NOT NULL,
    status           ENUM('Pending','Accepted','Rejected','Completed') NOT NULL DEFAULT 'Pending',
    rejection_reason TEXT NULL,
    assigned_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    responded_at     DATETIME NULL,
    FOREIGN KEY (complaint_id) REFERENCES complaints(complaint_id) ON DELETE CASCADE,
    FOREIGN KEY (department_id) REFERENCES departments(department_id) ON DELETE CASCADE,
    FOREIGN KEY (staff_id) REFERENCES users(user_id) ON DELETE SET NULL,
    FOREIGN KEY (assigned_by) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE complaint_updates (
    update_id    INT AUTO_INCREMENT PRIMARY KEY,
    complaint_id INT NOT NULL,
    updated_by   INT NOT NULL,
    old_status   VARCHAR(25) NULL,
    new_status   VARCHAR(25) NOT NULL,
    remarks      TEXT NULL,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (complaint_id) REFERENCES complaints(complaint_id) ON DELETE CASCADE,
    FOREIGN KEY (updated_by) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE attachments (
    attachment_id     INT AUTO_INCREMENT PRIMARY KEY,
    complaint_id      INT NOT NULL,
    uploaded_by       INT NOT NULL,
    attachment_type   ENUM('issue','resolution') NOT NULL DEFAULT 'issue',
    file_path         VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NULL,
    uploaded_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (complaint_id) REFERENCES complaints(complaint_id) ON DELETE CASCADE,
    FOREIGN KEY (uploaded_by) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE feedback (
    feedback_id  INT AUTO_INCREMENT PRIMARY KEY,
    complaint_id INT NOT NULL UNIQUE,
    user_id      INT NOT NULL,
    rating       TINYINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    comments     TEXT NULL,
    created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (complaint_id) REFERENCES complaints(complaint_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE notifications (
    notification_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id         INT NOT NULL,
    complaint_id    INT NULL,
    message         VARCHAR(255) NOT NULL,
    is_read         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (complaint_id) REFERENCES complaints(complaint_id) ON DELETE SET NULL
) ENGINE=InnoDB;