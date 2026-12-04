PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS Rooms (
 Id INTEGER PRIMARY KEY, Number TEXT NOT NULL UNIQUE,
 Capacity INTEGER NOT NULL CHECK(Capacity > 0)
);
CREATE TABLE IF NOT EXISTS Students (
 Id INTEGER PRIMARY KEY, FullName TEXT NOT NULL CHECK(length(trim(FullName)) > 0),
 GroupName TEXT NOT NULL CHECK(length(trim(GroupName)) > 0),
 Card TEXT NOT NULL UNIQUE CHECK(length(trim(Card)) > 0)
);
CREATE TABLE IF NOT EXISTS Settlements (
 Id INTEGER PRIMARY KEY, StudentId INTEGER NOT NULL REFERENCES Students(Id),
 RoomId INTEGER NOT NULL REFERENCES Rooms(Id),
 CheckIn TEXT NOT NULL DEFAULT (datetime('now','localtime')),
 CheckOut TEXT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS UX_ActiveStudent ON Settlements(StudentId) WHERE CheckOut IS NULL;
CREATE TRIGGER IF NOT EXISTS TR_RoomCapacity BEFORE INSERT ON Settlements
WHEN NEW.CheckOut IS NULL AND (SELECT COUNT(*) FROM Settlements WHERE RoomId=NEW.RoomId AND CheckOut IS NULL) >= (SELECT Capacity FROM Rooms WHERE Id=NEW.RoomId)
BEGIN SELECT RAISE(ABORT, 'ROOM_FULL'); END;
CREATE TABLE IF NOT EXISTS AppMetadata (Key TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS ArchivedRooms (RoomId INTEGER PRIMARY KEY REFERENCES Rooms(Id));
CREATE TRIGGER IF NOT EXISTS TR_RoomCapacityUpdate BEFORE UPDATE OF Capacity ON Rooms
WHEN NEW.Capacity < (SELECT COUNT(*) FROM Settlements WHERE RoomId=OLD.Id AND CheckOut IS NULL)
BEGIN SELECT RAISE(ABORT, 'CAPACITY_BELOW_OCCUPIED'); END;
CREATE TRIGGER IF NOT EXISTS TR_RoomArchive BEFORE INSERT ON ArchivedRooms
WHEN EXISTS(SELECT 1 FROM Settlements WHERE RoomId=NEW.RoomId AND CheckOut IS NULL)
BEGIN SELECT RAISE(ABORT, 'ROOM_OCCUPIED'); END;
CREATE TRIGGER IF NOT EXISTS TR_RoomArchivedCheckIn BEFORE INSERT ON Settlements
WHEN NEW.CheckOut IS NULL AND EXISTS(SELECT 1 FROM ArchivedRooms WHERE RoomId=NEW.RoomId)
BEGIN SELECT RAISE(ABORT, 'ROOM_ARCHIVED'); END;
DROP VIEW IF EXISTS RoomSummary;
CREATE VIEW RoomSummary AS
 SELECT r.Id, r.Number, r.Capacity, COUNT(s.Id) AS Occupied, r.Capacity-COUNT(s.Id) AS Free
 FROM Rooms r LEFT JOIN Settlements s ON s.RoomId=r.Id AND s.CheckOut IS NULL WHERE NOT EXISTS(SELECT 1 FROM ArchivedRooms a WHERE a.RoomId=r.Id) GROUP BY r.Id;
CREATE VIEW IF NOT EXISTS SettlementSummary AS
 SELECT x.Id,x.StudentId,x.RoomId,s.FullName,r.Number AS RoomNumber,x.CheckIn,x.CheckOut
 FROM Settlements x JOIN Students s ON s.Id=x.StudentId JOIN Rooms r ON r.Id=x.RoomId;

CREATE TABLE IF NOT EXISTS Users (
 Id INTEGER PRIMARY KEY, Login TEXT NOT NULL UNIQUE COLLATE NOCASE,
 Salt TEXT NOT NULL, PasswordHash TEXT NOT NULL,
 Role TEXT NOT NULL CHECK(Role IN ('admin','student')),
 StudentId INTEGER UNIQUE REFERENCES Students(Id),
 CHECK((Role='admin' AND StudentId IS NULL) OR (Role='student' AND StudentId IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS Applications (
 Id INTEGER PRIMARY KEY, StudentId INTEGER NOT NULL REFERENCES Students(Id),
 RoomId INTEGER REFERENCES Rooms(Id) ON DELETE SET NULL, RoomNumber TEXT NOT NULL,
 Status TEXT NOT NULL DEFAULT 'pending' CHECK(Status IN ('pending','approved','rejected')),
 CreatedAt TEXT NOT NULL DEFAULT (datetime('now','localtime')),
 DecidedAt TEXT, DecidedBy INTEGER REFERENCES Users(Id)
);
CREATE UNIQUE INDEX IF NOT EXISTS UX_PendingApplication ON Applications(StudentId) WHERE Status='pending';
CREATE VIEW IF NOT EXISTS ApplicationSummary AS SELECT a.Id,a.StudentId,s.FullName,a.RoomId,a.RoomNumber,a.Status,a.CreatedAt,a.DecidedAt FROM Applications a JOIN Students s ON s.Id=a.StudentId;

-- Student administration migration: safe for existing databases.
CREATE TABLE IF NOT EXISTS StudentState (
 StudentId INTEGER PRIMARY KEY REFERENCES Students(Id) ON DELETE CASCADE,
 Blocked INTEGER NOT NULL DEFAULT 0 CHECK(Blocked IN (0,1)),
 Archived INTEGER NOT NULL DEFAULT 0 CHECK(Archived IN (0,1))
);
CREATE TRIGGER IF NOT EXISTS TR_ArchivedStudentCheckIn BEFORE INSERT ON Settlements
WHEN EXISTS(SELECT 1 FROM StudentState WHERE StudentId=NEW.StudentId AND Archived=1)
BEGIN SELECT RAISE(ABORT, 'STUDENT_ARCHIVED'); END;
CREATE TRIGGER IF NOT EXISTS TR_ArchivedStudentApply BEFORE INSERT ON Applications
WHEN EXISTS(SELECT 1 FROM StudentState WHERE StudentId=NEW.StudentId AND Archived=1)
BEGIN SELECT RAISE(ABORT, 'STUDENT_ARCHIVED'); END;
