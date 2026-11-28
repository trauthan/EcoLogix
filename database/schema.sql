-- EcoLogix database, following synopsis section 7 (Table Architecture), 3NF.
-- To rebuild an existing database from scratch, run first:  DROP DATABASE EcoLogixDB;

-- Required for the computed column DistanceTraveledKM (SSMS sets these by default, sqlcmd does not).
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
GO

-- 1. Create the EcoLogix Database
CREATE DATABASE EcoLogixDB;
GO

USE EcoLogixDB;
GO

-- 2. TRUCKS: fleet vehicles. CO2 emission factors are standard values per EngineType (emissions.py).
CREATE TABLE TRUCKS (
    VehicleID          INT IDENTITY(1,1) PRIMARY KEY,
    LicensePlate       VARCHAR(20)  NOT NULL UNIQUE,
    EngineType         VARCHAR(30)  NOT NULL
        CONSTRAINT CK_TRUCKS_EngineType CHECK (EngineType IN ('Diesel', 'Petrol', 'Biodiesel', 'CNG', 'Electric')),
    FuelCapacityLitres DECIMAL(6,2) NULL
        CONSTRAINT CK_TRUCKS_FuelCapacity CHECK (FuelCapacityLitres > 0)  -- used for fuel validation checks
);

-- 3. ROUTES: city pairs (input for Geopy) with their baseline distance.
CREATE TABLE ROUTES (
    RouteID            INT IDENTITY(1,1) PRIMARY KEY,
    SourceCity         VARCHAR(50)  NOT NULL,
    DestinationCity    VARCHAR(50)  NOT NULL,
    StandardDistanceKM DECIMAL(7,2) NOT NULL CONSTRAINT CK_ROUTES_Distance CHECK (StandardDistanceKM > 0),
    CONSTRAINT UQ_ROUTES_CityPair UNIQUE (SourceCity, DestinationCity),
    CONSTRAINT CK_ROUTES_Cities CHECK (SourceCity <> DestinationCity)
);

-- 4. USERS: login accounts. PasswordHash = SHA-256 hex digest, never the plain password.
CREATE TABLE USERS (
    UserID       INT IDENTITY(1,1) PRIMARY KEY,
    Username     VARCHAR(50) NOT NULL UNIQUE,
    PasswordHash CHAR(64)    NOT NULL,
    Role         VARCHAR(20) NOT NULL CONSTRAINT CK_USERS_Role CHECK (Role IN ('Driver', 'Auditor'))
);

-- 5. DRIVER_LOGS: one row per completed shift / trip.
CREATE TABLE DRIVER_LOGS (
    LogID              INT IDENTITY(1,1) PRIMARY KEY,
    DriverID           INT NOT NULL FOREIGN KEY REFERENCES USERS(UserID),
    VehicleID          INT NOT NULL FOREIGN KEY REFERENCES TRUCKS(VehicleID),
    RouteID            INT NOT NULL FOREIGN KEY REFERENCES ROUTES(RouteID),
    OdometerStart      INT NOT NULL CONSTRAINT CK_DRIVER_LOGS_OdoStart CHECK (OdometerStart >= 0),
    OdometerEnd        INT NOT NULL,
    DistanceTraveledKM AS (OdometerEnd - OdometerStart) PERSISTED,
    FuelUsedLitres     DECIMAL(6,2) NOT NULL CONSTRAINT CK_DRIVER_LOGS_Fuel CHECK (FuelUsedLitres >= 0),
    LogDate            DATE NOT NULL DEFAULT CAST(GETDATE() AS DATE),
    CONSTRAINT CK_DRIVER_LOGS_Odometer CHECK (OdometerEnd > OdometerStart)
);

-- 6. CARBON_AUDITS: calculated CO2 per log. UNIQUE LogID enforces the 1:1 relationship.
CREATE TABLE CARBON_AUDITS (
    AuditID          INT IDENTITY(1,1) PRIMARY KEY,
    LogID            INT NOT NULL UNIQUE FOREIGN KEY REFERENCES DRIVER_LOGS(LogID) ON DELETE CASCADE,
    CalculatedCO2KG  DECIMAL(8,2) NOT NULL CONSTRAINT CK_CARBON_AUDITS_CO2 CHECK (CalculatedCO2KG >= 0),
    ComplianceStatus VARCHAR(5)   NOT NULL CONSTRAINT CK_CARBON_AUDITS_Status CHECK (ComplianceStatus IN ('GREEN', 'RED'))
);
GO

-- 7. Report views (synopsis section 11). Power BI and the portal's Reports page read these.
CREATE VIEW vw_DailyFleetLogSummary AS
SELECT d.LogDate, d.LogID, u.Username AS Driver, t.LicensePlate, t.EngineType,
       r.SourceCity + ' to ' + r.DestinationCity AS Route,
       d.DistanceTraveledKM, d.FuelUsedLitres, c.CalculatedCO2KG, c.ComplianceStatus
FROM DRIVER_LOGS d
JOIN USERS u  ON u.UserID = d.DriverID
JOIN TRUCKS t ON t.VehicleID = d.VehicleID
JOIN ROUTES r ON r.RouteID = d.RouteID
LEFT JOIN CARBON_AUDITS c ON c.LogID = d.LogID;
GO

CREATE VIEW vw_CarbonComplianceReport AS
SELECT d.LogID, d.LogDate, u.Username AS Driver, t.LicensePlate, t.EngineType,
       r.SourceCity, r.DestinationCity, d.DistanceTraveledKM, c.CalculatedCO2KG,
       CAST(c.CalculatedCO2KG * 1000.0 / d.DistanceTraveledKM AS DECIMAL(10,1)) AS CO2PerKmG,
       c.ComplianceStatus
FROM CARBON_AUDITS c
JOIN DRIVER_LOGS d ON d.LogID = c.LogID
JOIN USERS u  ON u.UserID = d.DriverID
JOIN TRUCKS t ON t.VehicleID = d.VehicleID
JOIN ROUTES r ON r.RouteID = d.RouteID;
GO

CREATE VIEW vw_FuelConsumptionAnalysis AS
SELECT t.EngineType, COUNT(*) AS Trips,
       SUM(d.DistanceTraveledKM) AS TotalDistanceKM, SUM(d.FuelUsedLitres) AS TotalFuelUsed,
       SUM(c.CalculatedCO2KG) AS TotalCO2KG,
       CAST(SUM(c.CalculatedCO2KG) * 1000.0 / NULLIF(SUM(d.DistanceTraveledKM), 0) AS DECIMAL(10,1)) AS CO2PerKmG
FROM CARBON_AUDITS c
JOIN DRIVER_LOGS d ON d.LogID = c.LogID
JOIN TRUCKS t ON t.VehicleID = d.VehicleID
GROUP BY t.EngineType;
GO

CREATE VIEW vw_RouteEfficiencyReport AS
SELECT r.RouteID, r.SourceCity, r.DestinationCity, r.StandardDistanceKM, COUNT(*) AS Trips,
       CAST(AVG(CAST(d.DistanceTraveledKM AS DECIMAL(10,2))) AS DECIMAL(10,1)) AS AvgActualDistanceKM,
       SUM(c.CalculatedCO2KG) AS TotalCO2KG,
       CAST(SUM(c.CalculatedCO2KG) * 1000.0 / NULLIF(SUM(d.DistanceTraveledKM), 0) AS DECIMAL(10,1)) AS CO2PerKmG,
       SUM(CASE WHEN c.ComplianceStatus = 'RED' THEN 1 ELSE 0 END) AS RedTrips
FROM CARBON_AUDITS c
JOIN DRIVER_LOGS d ON d.LogID = c.LogID
JOIN ROUTES r ON r.RouteID = d.RouteID
GROUP BY r.RouteID, r.SourceCity, r.DestinationCity, r.StandardDistanceKM;
GO

CREATE VIEW vw_VehiclePerformanceReport AS
SELECT t.VehicleID, t.LicensePlate, t.EngineType, COUNT(*) AS Trips,
       SUM(d.DistanceTraveledKM) AS TotalDistanceKM, SUM(d.FuelUsedLitres) AS TotalFuelUsed,
       SUM(c.CalculatedCO2KG) AS TotalCO2KG,
       CAST(SUM(c.CalculatedCO2KG) * 1000.0 / NULLIF(SUM(d.DistanceTraveledKM), 0) AS DECIMAL(10,1)) AS CO2PerKmG,
       SUM(CASE WHEN c.ComplianceStatus = 'RED' THEN 1 ELSE 0 END) AS RedTrips
FROM CARBON_AUDITS c
JOIN DRIVER_LOGS d ON d.LogID = c.LogID
JOIN TRUCKS t ON t.VehicleID = d.VehicleID
GROUP BY t.VehicleID, t.LicensePlate, t.EngineType;
GO

-- 8. Seed data
INSERT INTO TRUCKS (LicensePlate, EngineType, FuelCapacityLitres) VALUES
('DL-3C-AA-1111', 'Diesel',    400.00),
('MH-01-BB-2222', 'Biodiesel', 350.00),
('HR-26-DD-4444', 'CNG',       120.00),  -- CNG measured in kg
('KA-03-CC-3333', 'Electric',  NULL);    -- no fuel tank

INSERT INTO ROUTES (SourceCity, DestinationCity, StandardDistanceKM) VALUES
('Delhi',  'Mumbai', 1400.00),
('Delhi',  'Jaipur',  270.00),
('Mumbai', 'Pune',    150.00);

-- Demo accounts (change these passwords before real use, e.g. with create_user.py):
--   driver1  / Driver@123
--   auditor1 / Auditor@123
INSERT INTO USERS (Username, PasswordHash, Role) VALUES
('driver1',  '388fc22c686505ce88b59e2a9b1deef93dc9b855580578ea704aa383d63ee1fd', 'Driver'),
('auditor1', 'b42c16f05c16e60eded3f4460bcf0b41b5c49e9ccc453e70799409d88575b7f8', 'Auditor');
GO
