FoodFlow – Order-to-Audit Management System
Project Overview

FoodFlow is a web-based system for managing the operations of a small food manufacturing business.

It supports inventory management, production, sales orders, GST invoicing, dispatch, payments, costing and business reports.

Technology Stack
Backend: Python Flask
Database: MySQL
Frontend: HTML, CSS, Bootstrap
Reports: CSV export
Main Features
User login and role-based access
Customer, supplier and product management
Purchase and stock management
Production and material consumption
Sales order submission and approval
GST invoice generation
Product dispatch
Payment and outstanding balance tracking
Stock, GST, payment and production reports
Installation
Install Python and MySQL.
Create the foodflow database.
Import database.sql using MySQL Workbench.
Configure the database connection in database.py.
Install the required Python packages: pip install -r requirements.txt
Start the Flask application: python app.py
Open http://127.0.0.1:5000
User Roles
Salesman
Admin
Production
Accountant
Owner
Workflow

Purchase → Inventory → Production → Sales Order → Approval → Invoice → Dispatch → Payment → Reports

Reports
Stock Summary
Sales and GST Report
Outstanding Payment Report
Production Cost Report
Project Status

Internship prototype – functional testing and final verification in progress.