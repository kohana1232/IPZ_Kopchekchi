INSERT INTO Rooms(Id,Number,Capacity) SELECT 1,'101',2 WHERE NOT EXISTS(SELECT 1 FROM AppMetadata WHERE Key='seeded');
INSERT INTO Rooms(Id,Number,Capacity) SELECT 2,'102',3 WHERE NOT EXISTS(SELECT 1 FROM AppMetadata WHERE Key='seeded');
INSERT INTO Rooms(Id,Number,Capacity) SELECT 3,'201',1 WHERE NOT EXISTS(SELECT 1 FROM AppMetadata WHERE Key='seeded');
INSERT INTO Students(Id,FullName,GroupName,Card) SELECT 1,'Іван Петренко','КІ-302','ST001' WHERE NOT EXISTS(SELECT 1 FROM AppMetadata WHERE Key='seeded');
INSERT INTO Students(Id,FullName,GroupName,Card) SELECT 2,'Олена Коваль','КІ-301','ST002' WHERE NOT EXISTS(SELECT 1 FROM AppMetadata WHERE Key='seeded');
INSERT INTO Students(Id,FullName,GroupName,Card) SELECT 3,'Андрій Бондар','КІ-303','ST003' WHERE NOT EXISTS(SELECT 1 FROM AppMetadata WHERE Key='seeded');
INSERT INTO Settlements(StudentId,RoomId,CheckIn) SELECT 1,1,'2026-09-01 09:00:00' WHERE NOT EXISTS(SELECT 1 FROM AppMetadata WHERE Key='seeded');
INSERT INTO AppMetadata(Key) VALUES('seeded') ON CONFLICT DO NOTHING;
