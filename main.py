import sys
import pyodbc
from PyQt6 import QtWidgets, uic, QtCore
from PyQt6.QtCore import Qt, QDate, QTime
from PyQt6.QtWidgets import (
                                QApplication,
                                QMainWindow,
                                QTableWidgetItem,
                                QHeaderView,
                                QMessageBox,
                            )

SERVER_NAME = r"DESKTOP-71GISM9\FSSQLSERVER"
DATABASE_NAME = "SalonDB"  
USE_WINDOWS_AUTH = True

def get_db_connection():
    """Creates and returns a pyodbc connection to SQL Server."""
    conn_str = (
                    f"DRIVER={{ODBC Driver 17 for SQL Server}};"
                    f"SERVER={SERVER_NAME};"
                    f"DATABASE={DATABASE_NAME};"
                    f"Trusted_Connection=yes;"
                    f"TrustServerCertificate=yes;"
                )   
    return pyodbc.connect(conn_str)


def show_message(title, text, icon=QMessageBox.Icon.Information):
    """Helper function to display popup message boxes (From Lab 1 & Lab 2)."""
    msg_box = QMessageBox()
    msg_box.setIcon(icon)
    msg_box.setWindowTitle(title)
    msg_box.setText(text)
    msg_box.exec()


# ==============================================================================
# UI SCREEN 1: SIGN UP SCREEN (Functional Requirement 1)
# ==============================================================================
class SignupWindow(QMainWindow):
    def __init__(self, login_window):
        super(SignupWindow, self).__init__()
        uic.loadUi("Signup window.ui", self)
        self.login_window = login_window

        self.SignupConfirmButton.clicked.connect(self.register_customer)
        self.SignupBackButton.clicked.connect(self.go_back)

    def register_customer(self):
        """Validates unique CNIC/Username and inserts a new Customer."""
        name = self.SignupNameInput_2.text().strip()
        phone = self.SignupPhoneInput.text().strip()
        email = self.SignupEmailInput.text().strip()
        cnic = self.SignupCnicInput.text().strip()
        username = self.SignupUsernameInput.text().strip()
        password = self.SignupPasswordInput.text().strip()

        if not all([name, phone, email, cnic, username, password]):
            show_message("Error", "All fields are required.")
            return

        conn = get_db_connection()
        cursor = conn.cursor()

        # Check if CNIC already exists
        cursor.execute("select 1 from Customer where CNIC = ?", (cnic,))
        if cursor.fetchone():
            conn.close()
            show_message("Registration Error", "CNIC already registered.")
            return

        # Check if Username is taken in Customer or Employee
        cursor.execute(
            """
            select 1 from Customer where Username = ?
            union
            select 1 from Employee where Username = ?
            """,
            (username, username),
        )
        if cursor.fetchone():
            conn.close()
            show_message("Registration Error", "Username already taken.")
            return

        # Insert new customer
        cursor.execute(
            """
            insert into Customer (CNIC, Name, Phone, Email, Username, Password)
            values (?, ?, ?, ?, ?, ?)
            """,
            (cnic, name, phone, email, username, password),
        )
        conn.commit()
        conn.close()

        show_message("Success", "Account created successfully!")
        self.go_back()

    def go_back(self):
        self.login_window.show()
        self.close()


# ==============================================================================
# UI SCREEN 2: LOGIN SCREEN (Functional Requirement 2 - Entry Point)
# ==============================================================================
class LoginWindow(QMainWindow):
    def __init__(self):
        super(LoginWindow, self).__init__()
        uic.loadUi("Login window.ui", self)

        # Mask password characters
        self.LoginPasswordInput.setEchoMode(QtWidgets.QLineEdit.EchoMode.Password)

        # Connect buttons to their handler functions
        self.LoginConfirmButton.clicked.connect(self.handle_login)
        self.LoginGoToSignupButton.clicked.connect(self.open_signup_screen)

    def handle_login(self):
        """Checks credentials against Customer and Employee tables."""
        username = self.LoginUsernameInput.text().strip()
        password = self.LoginPasswordInput.text().strip()

        if not username or not password:
            show_message("Validation Error", "Please enter both username and password.")
            return

        conn = get_db_connection()
        cursor = conn.cursor()

        # 1. Check Customer table first
        cursor.execute(
            "select CNIC, Name from Customer where Username = ? and Password = ?",
            (username, password),
        )
        customer_row = cursor.fetchone()

        if customer_row:
            cnic, name = customer_row[0], customer_row[1]
            conn.close()
            self.customer_main = CustomerMainWindow(cnic, name)
            self.customer_main.show()
            self.close()
            return

        # 2. Check Employee table (distinguish Admin vs Stylist/Employee)
        cursor.execute(
            "select CNIC, Name from Employee where Username = ? and Password = ?",
            (username, password),
        )
        employee_row = cursor.fetchone()
        conn.close()

        if employee_row:
            cnic, name = employee_row[0], employee_row[1]
            # If username is 'admin' (or your admin flag), open Admin Main Page
            if username.lower() == "admin":
                self.admin_main = AdminMainWindow(cnic, name)
                self.admin_main.show()
            else:
                self.employee_main = EmployeeMainWindow(cnic, name)
                self.employee_main.show()
            self.close()
        else:
            show_message("Login Failed", "Invalid username or password.")

    def open_signup_screen(self):
        """Opens the Customer Sign-Up screen."""
        self.signup_window = SignupWindow(self)
        self.signup_window.show()
        self.hide()


# ==============================================================================
# UI SCREEN 3 & 4: VIEW PROFILE & EDIT PROFILE (FR 3 & FR 4)
# ==============================================================================
class ProfileWindow(QMainWindow):
    def __init__(self, user_cnic, user_role, previous_window):
        super(ProfileWindow, self).__init__()
        uic.loadUi("Profile.ui", self)
        self.user_cnic = user_cnic
        self.user_role = user_role  # "Customer", "Employee", or "Admin"
        self.previous_window = previous_window

        # Make all display fields read-only (From Lab 2)
        self.ProfileNameDisplay.setReadOnly(True)
        self.ProfilePhoneDisplay.setReadOnly(True)
        self.ProfileEmailDisplay.setReadOnly(True)
        self.ProfileCnicDisplay.setReadOnly(True)
        self.ProfileUsernameDisplay.setReadOnly(True)
        self.ProfileTypeDisplay.setReadOnly(True)

        self.load_profile_data()

        self.ProfileEditButton.clicked.connect(self.open_edit_profile)
        self.ProfileBackButton.clicked.connect(self.go_back)

    def load_profile_data(self):
        """Fetches user details from Customer or Employee table."""
        table_name = "Customer" if self.user_role == "Customer" else "Employee"
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            f"select Name, Phone, Email, CNIC, Username from {table_name} where CNIC = ?",
            (self.user_cnic,),
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            self.ProfileNameDisplay.setText(str(row[0]))
            self.ProfilePhoneDisplay.setText(str(row[1]))
            self.ProfileEmailDisplay.setText(str(row[2]))
            self.ProfileCnicDisplay.setText(str(row[3]))
            self.ProfileUsernameDisplay.setText(str(row[4]))
            self.ProfileTypeDisplay.setText(self.user_role)

    def open_edit_profile(self):
        self.edit_window = ProfileEditWindow(self.user_cnic, self.user_role, self)
        self.edit_window.show()
        self.hide()

    def go_back(self):
        self.previous_window.show()
        self.close()


class ProfileEditWindow(QMainWindow):
    def __init__(self, user_cnic, user_role, profile_window):
        super(ProfileEditWindow, self).__init__()
        uic.loadUi("Profile Edit.ui", self)
        self.user_cnic = user_cnic
        self.user_role = user_role
        self.profile_window = profile_window

        self.prefill_current_values()

        self.ProfileEditConfirmButton.clicked.connect(self.save_profile_changes)
        self.ProfileEditBackButton.clicked.connect(self.go_back)

    def prefill_current_values(self):
        table_name = "Customer" if self.user_role == "Customer" else "Employee"
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            f"select Username, Phone, Email, Password from {table_name} where CNIC = ?",
            (self.user_cnic,),
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            self.EditUsernameInput.setText(str(row[0]))
            self.EditPhoneInput.setText(str(row[1]))
            self.EditEmailInput.setText(str(row[2]))
            self.EditPasswordInput.setText(str(row[3]))

    def save_profile_changes(self):
        """Updates Username, Phone, Email, and Password in the database."""
        new_username = self.EditUsernameInput.text().strip()
        new_phone = self.EditPhoneInput.text().strip()
        new_email = self.EditEmailInput.text().strip()
        new_password = self.EditPasswordInput.text().strip()

        table_name = "Customer" if self.user_role == "Customer" else "Employee"
        conn = get_db_connection()
        cursor = conn.cursor()

        # Ensure new username is not taken by someone else
        cursor.execute(
            """
            select 1 from Customer where Username = ? and CNIC <> ?
            union
            select 1 from Employee where Username = ? and CNIC <> ?
            """,
            (new_username, self.user_cnic, new_username, self.user_cnic),
        )
        if cursor.fetchone():
            conn.close()
            show_message("Error", "Username already taken.")
            return

        cursor.execute(
            f"""
            update {table_name}
            set Username = ?, Phone = ?, Email = ?, Password = ?
            where CNIC = ?
            """,
            (new_username, new_phone, new_email, new_password, self.user_cnic),
        )
        conn.commit()
        conn.close()

        show_message("Success", "Profile updated successfully!")
        self.profile_window.load_profile_data()
        self.go_back()

    def go_back(self):
        self.profile_window.show()
        self.close()


# ==============================================================================
# UI SCREEN 5: ADMIN MAIN PAGE (FR 5)
# ==============================================================================
class AdminMainWindow(QMainWindow):
    def __init__(self, admin_cnic, admin_name):
        super(AdminMainWindow, self).__init__()
        uic.loadUi("Admin Main page.ui", self)
        self.admin_cnic = admin_cnic
        self.admin_name = admin_name

        self.AdminServiceCatalogEditButton.clicked.connect(self.open_admin_services)
        self.AdminSpecialDiscountsButton.clicked.connect(self.open_admin_discounts)
        self.AdminAppointmentsButton.clicked.connect(self.open_all_appointments)
        self.AdminRegisterEmployeeButton.clicked.connect(self.open_add_employee)
        self.AdminEmployeeWorkingHoursButton.clicked.connect(self.open_employee_working_hours)
        self.AdminProfileButton.clicked.connect(self.open_profile)

    def open_admin_services(self):
        self.srv_win = AdminServiceCatalogWindow(self)
        self.srv_win.show()
        self.hide()

    def open_admin_discounts(self):
        self.disc_win = AdminDiscountWindow(self)
        self.disc_win.show()
        self.hide()

    def open_all_appointments(self):
        self.app_win = AppointmentsMonitorWindow("Admin", self.admin_cnic, self)
        self.app_win.show()
        self.hide()

    def open_add_employee(self):
        self.emp_win = AdminAddEmployeeWindow(self)
        self.emp_win.show()
        self.hide()

    def open_employee_working_hours(self):
        self.wh_win = AdminEmployeeWorkingHoursWindow(self)
        self.wh_win.show()
        self.hide()

    def open_profile(self):
        self.prof_win = ProfileWindow(self.admin_cnic, "Admin", self)
        self.prof_win.show()
        self.hide()


# ==============================================================================
# UI SCREEN 6.A: ADMIN SERVICE CATALOG (FR 6)
# ==============================================================================
class AdminServiceCatalogWindow(QMainWindow):
    def __init__(self, previous_window):
        super(AdminServiceCatalogWindow, self).__init__()
        uic.loadUi("Admin Service Catalog.ui", self)
        self.previous_window = previous_window

        self.populate_admin_services()

        self.AdminServiceAddButton.clicked.connect(self.open_add_service)
        self.AdminServiceDeleteButton.clicked.connect(self.delete_selected_service)
        self.AdminServiceBackButton.clicked.connect(self.go_back)

    def populate_admin_services(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("select Service_Name, Description, Price from Service")
        services = cursor.fetchall()

        self.AdminServiceTable.setRowCount(0)
        for row_idx, srv in enumerate(services):
            service_name, desc, price = srv[0], srv[1], srv[2]

            cursor.execute(
                """
                select Name from Employee
                where CNIC in (select Staff from [Employee-Service] where Service_Name = ?)
                """,
                (service_name,),
            )
            staff_list = ", ".join([r[0] for r in cursor.fetchall()])

            self.AdminServiceTable.insertRow(row_idx)
            row_values = [str(row_idx + 1), str(service_name), str(desc), str(price), staff_list]
            for col_idx, val in enumerate(row_values):
                item = QTableWidgetItem(val)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.AdminServiceTable.setItem(row_idx, col_idx, item)

        conn.close()
        self.AdminServiceTable.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

    def delete_selected_service(self):
        """Deletes selected service after confirmation dialog (From Lab 2)."""
        selected_row = self.AdminServiceTable.currentRow()
        if selected_row < 0:
            show_message("Warning", "Please select a service row to delete.")
            return

        service_name = self.AdminServiceTable.item(selected_row, 1).text()
        confirm = QMessageBox.warning(
            self,
            "Delete Service",
            f"Are you sure you want to delete '{service_name}'?",
            QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.No,
        )

        if confirm == QMessageBox.StandardButton.Yes:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("delete from Discount where Service_Name = ?", (service_name,))
            cursor.execute("delete from [Employee-Service] where Service_Name = ?", (service_name,))
            cursor.execute("delete from Service where Service_Name = ?", (service_name,))
            conn.commit()
            conn.close()

            self.populate_admin_services()
            show_message("Deleted", "Service removed successfully.")

    def open_add_service(self):
        self.add_srv_win = AddServiceWindow(self)
        self.add_srv_win.show()
        self.hide()

    def go_back(self):
        self.previous_window.show()
        self.close()


# ==============================================================================
# UI SCREEN 6.B: ADMIN ADD SERVICE (FR 6)
# ==============================================================================
class AddServiceWindow(QMainWindow):
    def __init__(self, catalog_window):
        super(AddServiceWindow, self).__init__()
        uic.loadUi("Add Service.ui", self)
        self.catalog_window = catalog_window

        self.AddServiceConfirm.clicked.connect(self.save_new_service)
        self.AddServiceBack.clicked.connect(self.go_back)

    def save_new_service(self):
        service_name = self.AddServiceNameInput.text().strip()
        description = self.AddServiceDescriptionInput.toPlainText().strip()
        price_text = self.AddServicePriceInput.text().strip()
        staff_names_raw = self.AddServiceStaffInput.text().strip()

        if not all([service_name, description, price_text, staff_names_raw]):
            show_message("Error", "Please fill in all fields.")
            return

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("select 1 from Service where Service_Name = ?", (service_name,))
        if cursor.fetchone():
            conn.close()
            show_message("Error", "Service already exists.")
            return

        # Split comma-separated staff names, remove duplicates, and verify employees exist first
        staff_list = list(dict.fromkeys([s.strip() for s in staff_names_raw.split(",") if s.strip()]))
        valid_staff_cnics = []
        for staff_name in staff_list:
            cursor.execute(
                "select CNIC from Employee where lower(ltrim(rtrim(Name))) = lower(?)",
                (staff_name,),
            )
            emp_row = cursor.fetchone()
            if emp_row:
                valid_staff_cnics.append(emp_row[0])
            else:
                show_message("Warning", f"Staff member '{staff_name}' not found and skipped.")

        # Do not insert the service if no valid employee was found
        if not valid_staff_cnics:
            conn.close()
            show_message("Error", "Cannot add service without at least one valid employee.")
            return

        cursor.execute(
            "insert into Service (Service_Name, Description, Price) values (?, ?, ?)",
            (service_name, description, int(price_text)),
        )

        for staff_cnic in valid_staff_cnics:
            cursor.execute(
                "insert into [Employee-Service] (Service_Name, Staff) values (?, ?)",
                (service_name, staff_cnic),
            )

        conn.commit()
        conn.close()

        show_message("Success", "Service added successfully!")
        self.catalog_window.populate_admin_services()
        self.go_back()

    def go_back(self):
        self.catalog_window.show()
        self.close()

# ==============================================================================
# UI SCREEN 7.A: ADMIN DISCOUNT PAGE (FR 7)
# ==============================================================================
class AdminDiscountWindow(QMainWindow):
    def __init__(self, previous_window):
        super(AdminDiscountWindow, self).__init__()
        uic.loadUi("Admin Special Discount Page.ui", self)
        self.previous_window = previous_window

        self.populate_discounts()

        self.AdminDiscountAddButton.clicked.connect(self.open_add_discount)
        self.AdminDiscountDeleteButton.clicked.connect(self.delete_discount)
        self.AdminDiscountBackButton.clicked.connect(self.go_back)

    def populate_discounts(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            select Service_Name,
                   (select Price from Service where Service_Name = Discount.Service_Name) as Original_Price,
                   Discount,
                   Discounted_Price,
                   [From],
                   Till
            from Discount
            """
        )
        rows = cursor.fetchall()
        conn.close()

        self.AdminDiscountTable.setRowCount(0)
        for row_idx, row_data in enumerate(rows):
            self.AdminDiscountTable.insertRow(row_idx)
            for col_idx, val in enumerate(row_data):
                item = QTableWidgetItem(str(val))
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.AdminDiscountTable.setItem(row_idx, col_idx, item)

        self.AdminDiscountTable.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

    def delete_discount(self):
        selected_row = self.AdminDiscountTable.currentRow()
        if selected_row < 0:
            show_message("Warning", "Please select a discount row to delete.")
            return

        service_name = self.AdminDiscountTable.item(selected_row, 0).text()
        from_date = self.AdminDiscountTable.item(selected_row, 4).text()
        till_date = self.AdminDiscountTable.item(selected_row, 5).text()

        confirm = QMessageBox.warning(
            self,
            "Delete Discount",
            "Are you sure you want to delete this discount?",
            QMessageBox.StandardButton.Yes,
            QMessageBox.StandardButton.No,
        )

        if confirm == QMessageBox.StandardButton.Yes:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "delete from Discount where Service_Name = ? and [From] = ? and Till = ?",
                (service_name, from_date, till_date),
            )
            conn.commit()
            conn.close()
            self.populate_discounts()

    def open_add_discount(self):
        self.add_disc_win = AddDiscountWindow(self)
        self.add_disc_win.show()
        self.hide()

    def go_back(self):
        self.previous_window.show()
        self.close()


# ==============================================================================
# UI SCREEN 7.B: ADMIN ADD DISCOUNT (FR 7)
# ==============================================================================
# ==============================================================================
# UI SCREEN 7.B: ADMIN ADD DISCOUNT (FR 7)
# ==============================================================================
class AddDiscountWindow(QMainWindow):
    def __init__(self, discount_list_window):
        super(AddDiscountWindow, self).__init__()
        uic.loadUi("Add Discount.ui", self)
        self.discount_list_window = discount_list_window

        self.AddDiscountOriginalPriceInput.setReadOnly(True)
        self.AddDiscountedPriceInput.setReadOnly(True)
        self.AddDiscountFromDateEdit.setDate(QDate.currentDate())
        self.AddDiscountTillDateEdit.setDate(QDate.currentDate())

        # Auto-fill Original Price when Service name finishes editing
        self.AddDiscountServiceInput.editingFinished.connect(self.fetch_original_price)
        self.AddDiscountAmountInput.textChanged.connect(self.calculate_discounted_price)
        self.AddDiscountConfirm.clicked.connect(self.save_discount)
        self.AddDiscountBack.clicked.connect(self.go_back)

    def fetch_original_price(self):
        service_name = self.AddDiscountServiceInput.text().strip()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("select Price from Service where Service_Name = ?", (service_name,))
        row = cursor.fetchone()
        conn.close()

        if row:
            self.AddDiscountOriginalPriceInput.setText(str(row[0]))
        else:
            self.AddDiscountOriginalPriceInput.setText("")
        self.calculate_discounted_price()

    def calculate_discounted_price(self):
        orig_text = self.AddDiscountOriginalPriceInput.text().strip()
        disc_text = self.AddDiscountAmountInput.text().strip()

        if not orig_text or not disc_text:
            self.AddDiscountedPriceInput.setText("")
            return

        try:
            orig_price = int(orig_text)
            discount_val = int(disc_text)
            discounted_price = orig_price - (orig_price * discount_val // 100)
            self.AddDiscountedPriceInput.setText(str(discounted_price))
        except ValueError:
            self.AddDiscountedPriceInput.setText("")

    def save_discount(self):
        service_name = self.AddDiscountServiceInput.text().strip()
        discount_val = self.AddDiscountAmountInput.text().strip()
        discounted_price = self.AddDiscountedPriceInput.text().strip()
        from_date = self.AddDiscountFromDateEdit.date()
        till_date = self.AddDiscountTillDateEdit.date()

        if not all([service_name, discount_val, discounted_price]):
            show_message("Error", "Please enter a valid service and discount percentage.")
            return

        if int(discount_val) < 0 or int(discount_val) > 100:
            show_message("Error", "Discount must be between 0 and 100.")
            return

        if from_date > till_date:
            show_message("Date Error", "'From' date must be before or equal to 'Till' date.")
            return

        from_str = from_date.toString("yyyy-MM-dd")
        till_str = till_date.toString("yyyy-MM-dd")

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("select 1 from Service where Service_Name = ?", (service_name,))
        if not cursor.fetchone():
            conn.close()
            show_message("Error", "Service not found.")
            return

        cursor.execute(
            """
            select 1 from Discount
            where Service_Name = ? and [From] <= ? and Till >= ?
            """,
            (service_name, till_str, from_str),
        )
        if cursor.fetchone():
            conn.close()
            show_message("Overlap Error", "Discount already exists for this period.")
            return

        cursor.execute(
            """
            insert into Discount (Service_Name, Discount, Discounted_Price, [From], Till)
            values (?, ?, ?, ?, ?)
            """,
            (service_name, int(discount_val), int(discounted_price), from_str, till_str),
        )
        conn.commit()
        conn.close()

        show_message("Success", "Discount added successfully!")
        self.discount_list_window.populate_discounts()
        self.go_back()

    def go_back(self):
        self.discount_list_window.show()
        self.close()


# ==============================================================================
# UI SCREEN 8: ADMIN ADD EMPLOYEE PAGE (FR 8)
# ==============================================================================
class AdminAddEmployeeWindow(QMainWindow):
    def __init__(self, previous_window):
        super(AdminAddEmployeeWindow, self).__init__()
        uic.loadUi("Admin Add Employee.ui", self)
        self.previous_window = previous_window

        self.AddEmployeeConfirm.clicked.connect(self.create_employee)
        self.AddEmployeeCancel.clicked.connect(self.go_back)

    def create_employee(self):
        name = self.AddEmployeeNameInput.text().strip()
        phone = self.AddEmployeePhoneInput.text().strip()
        email = self.AddEmployeeEmailInput.text().strip()
        cnic = self.AddEmployeeCnicInput.text().strip()
        username = self.AddEmployeeUsernameInput.text().strip()
        password = self.AddEmployeePasswordInput.text().strip()

        if not all([name, phone, email, cnic, username, password]):
            show_message("Error", "All fields are required.")
            return

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            select 1 from Employee where CNIC = ?
            union
            select 1 from Customer where CNIC = ?
            """,
            (cnic, cnic),
        )
        if cursor.fetchone():
            conn.close()
            show_message("Error", "CNIC already registered.")
            return

        cursor.execute(
            """
            select 1 from Employee where Username = ?
            union
            select 1 from Customer where Username = ?
            """,
            (username, username),
        )
        if cursor.fetchone():
            conn.close()
            show_message("Error", "Username already taken.")
            return

        cursor.execute(
            """
            insert into Employee (CNIC, Name, Phone, Email, Username, Password)
            values (?, ?, ?, ?, ?, ?)
            """,
            (cnic, name, phone, email, username, password),
        )
        conn.commit()
        conn.close()

        show_message("Success", "Employee registered! Now assign their working hours.")
        # Transition directly to Admin Working Hours screen
        self.wh_admin_win = AdminEmployeeWorkingHoursWindow(self.previous_window)
        self.wh_admin_win.show()
        self.close()

    def go_back(self):
        self.previous_window.show()
        self.close()


# ==============================================================================
# UI SCREEN 9: ADMIN EDITING EMPLOYEE WORKING HOURS (FR 9)
# ==============================================================================
class AdminEmployeeWorkingHoursWindow(QMainWindow):
    def __init__(self, previous_window):
        super(AdminEmployeeWorkingHoursWindow, self).__init__()
        uic.loadUi("Admin (Employee Working Hours).ui", self)
        self.previous_window = previous_window

        # Group each day's checkbox and start/end combo boxes
        self.admin_day_controls = {
            "Monday": (self.AdminMondayCheckBox, self.AdminMondayStartCombo, self.AdminMondayEndCombo),
            "Tuesday": (self.AdminTuesdayCheckBox, self.AdminTuesdayStartCombo, self.AdminTuesdayEndCombo),
            "Wednesday": (self.AdminWednesdayCheckBox, self.AdminWednesdayStartCombo, self.AdminWednesdayEndCombo),
            "Thursday": (self.AdminThursdayCheckBox, self.AdminThursdayStartCombo, self.AdminThursdayEndCombo),
            "Friday": (self.AdminFridayCheckBox, self.AdminFridayStartCombo, self.AdminFridayEndCombo),
            "Saturday": (self.AdminSaturdayCheckBox, self.AdminSaturdayStartCombo, self.AdminSaturdayEndCombo),
            "Sunday": (self.AdminSundayCheckBox, self.AdminSundayStartCombo, self.AdminSundayEndCombo),
        }

        self.load_employees_and_times()

        # Enable/disable day time dropdowns when day checkbox is toggled (From Lab 1)
        for day_name, (cb, start_cb, end_cb) in self.admin_day_controls.items():
            start_cb.setEnabled(False)
            end_cb.setEnabled(False)
            cb.stateChanged.connect(
                lambda state, s=start_cb, e=end_cb: self.toggle_day_combos(state, s, e)
            )

        self.AdminWorkingHoursConfirm.clicked.connect(self.save_working_hours)
        self.AdminWorkingHoursBack.clicked.connect(self.go_back)

    def toggle_day_combos(self, state, start_combo, end_combo):
        is_checked = state == Qt.CheckState.Checked.value
        start_combo.setEnabled(is_checked)
        end_combo.setEnabled(is_checked)

    def load_employees_and_times(self):
        conn = get_db_connection()
        cursor = conn.cursor()

        # Populate Employee dropdown
        cursor.execute("select CNIC, Name from Employee")
        employees = cursor.fetchall()
        self.AdminSelectEmployeeCombo.clear()
        for cnic, name in employees:
            self.AdminSelectEmployeeCombo.addItem(name, cnic)

        # Populate Start/End time dropdowns from Timeslot table
        cursor.execute("select distinct Start_time, End_time from Timeslot order by Start_time")
        slots = cursor.fetchall()
        conn.close()

        start_times = sorted(list({str(s[0])[:5] for s in slots}))
        end_times = sorted(list({str(s[1])[:5] for s in slots}))

        for _, start_cb, end_cb in self.admin_day_controls.values():
            start_cb.clear()
            start_cb.addItems(start_times)
            end_cb.clear()
            end_cb.addItems(end_times)

    def save_working_hours(self):
        """Translates selected start/end hours into 1-hour rows in Timeslot-Working_Hours."""
        selected_cnic = self.AdminSelectEmployeeCombo.currentData()
        if not selected_cnic:
            show_message("Error", "Please select an employee.")
            return

        conn = get_db_connection()
        cursor = conn.cursor()

        for day_name, (cb, start_cb, end_cb) in self.admin_day_controls.items():
            # Remove old schedule for this day before inserting updated slots
            cursor.execute(
                "delete from [Timeslot-Working_Hours] where Employee_CNIC = ? and [Day] = ?",
                (selected_cnic, day_name),
            )

            if cb.isChecked():
                start_str = start_cb.currentText()
                end_str = end_cb.currentText()

                if start_str >= end_str:
                    conn.rollback()
                    conn.close()
                    show_message("Time Error", f"{day_name}: Start time must be less than end time.")
                    return

                # Fetch all 1-hour Timeslots falling between start_str and end_str
                cursor.execute(
                    """
                    select Start_time, End_time from Timeslot
                    where Start_time >= ? and End_time <= ?
                    """,
                    (start_str, end_str),
                )
                matching_slots = cursor.fetchall()
                for slot_start, slot_end in matching_slots:
                    cursor.execute(
                        """
                        insert into [Timeslot-Working_Hours] (Start_time, End_time, [Day], Employee_CNIC)
                        values (?, ?, ?, ?)
                        """,
                        (slot_start, slot_end, day_name, selected_cnic),
                    )

        conn.commit()
        conn.close()
        show_message("Success", "Employee working hours and timeslots saved!")
        self.go_back()

    def go_back(self):
        self.previous_window.show()
        self.close()


# ==============================================================================
# UI SCREEN 10: ALL APPOINTMENTS (FR 10)
# ==============================================================================
class AppointmentsMonitorWindow(QMainWindow):
    def __init__(self, viewer_role, viewer_cnic, previous_window):
        super(AppointmentsMonitorWindow, self).__init__()
        uic.loadUi("Appointments.ui", self)
        self.viewer_role = viewer_role
        self.viewer_cnic = viewer_cnic
        self.previous_window = previous_window

        self.load_appointments()
        self.AppointmentsBackButton.clicked.connect(self.go_back)

    def load_appointments(self):
        conn = get_db_connection()
        cursor = conn.cursor()

        if self.viewer_role == "Employee":
            cursor.execute(
                """
                select Service_Name as Service,
                       Date,
                       (select Name from Employee where CNIC = Appointment.Employee_CNIC) as Staff,
                       (select Name from Customer where CNIC = Appointment.Customer_CNIC) as Customer,
                       TimeIn,
                       TimeOut
                from Appointment
                where Employee_CNIC = ?
                order by Date desc, TimeIn asc
                """,
                (self.viewer_cnic,),
            )
        else:
            cursor.execute(
                """
                select Service_Name as Service,
                       Date,
                       (select Name from Employee where CNIC = Appointment.Employee_CNIC) as Staff,
                       (select Name from Customer where CNIC = Appointment.Customer_CNIC) as Customer,
                       TimeIn,
                       TimeOut
                from Appointment
                order by Date desc, TimeIn asc
                """
            )

        rows = cursor.fetchall()
        conn.close()

        self.AppointmentsTable.setRowCount(0)
        for row_idx, row_data in enumerate(rows):
            self.AppointmentsTable.insertRow(row_idx)
            for col_idx, val in enumerate(row_data):
                item = QTableWidgetItem(str(val))
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.AppointmentsTable.setItem(row_idx, col_idx, item)

        self.AppointmentsTable.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

    def go_back(self):
        self.previous_window.show()
        self.close()


# ==============================================================================
# UI SCREEN 11: EMPLOYEE MAIN PAGE (FR 11)
# ==============================================================================
class EmployeeMainWindow(QMainWindow):
    def __init__(self, employee_cnic, employee_name):
        super(EmployeeMainWindow, self).__init__()
        uic.loadUi("Employee Main page.ui", self)
        self.employee_cnic = employee_cnic
        self.employee_name = employee_name

        self.EmployeeServiceCatalogButton.clicked.connect(self.open_service_catalog)
        self.EmployeeAppointmentsButton.clicked.connect(self.open_appointments)
        self.EmployeeWorkingHoursButton.clicked.connect(self.open_working_hours)
        self.EmployeeProfileButton.clicked.connect(self.open_profile)

    def open_service_catalog(self):
        self.cat_win = CustomerServiceCatalogWindow(self.employee_cnic, self)
        self.cat_win.CustomerCatalogBookButton.setEnabled(False)
        self.cat_win.show()
        self.hide()

    def open_appointments(self):
        self.app_win = AppointmentsMonitorWindow("Employee", self.employee_cnic, self)
        self.app_win.show()
        self.hide()

    def open_working_hours(self):
        self.wh_win = EmployeeWorkingHoursWindow(self.employee_cnic, self.employee_name, self)
        self.wh_win.show()
        self.hide()

    def open_profile(self):
        self.prof_win = ProfileWindow(self.employee_cnic, "Employee", self)
        self.prof_win.show()
        self.hide()


# ==============================================================================
# UI SCREEN 12: EMPLOYEE WORKING HOURS (Read-Only View, FR 12)
# ==============================================================================
class EmployeeWorkingHoursWindow(QMainWindow):
    def __init__(self, employee_cnic, employee_name, previous_window):
        super(EmployeeWorkingHoursWindow, self).__init__()
        uic.loadUi("Employee Working hours.ui", self)
        self.employee_cnic = employee_cnic
        self.previous_window = previous_window

        self.EmployeeNameHeaderLabel.setText(employee_name)

        # Map each day name to its UI widgets (CheckBox, Start TimeEdit, End TimeEdit)
        self.day_widgets = {
            "Monday": (self.MondayCheckBox, self.MondayStartTimeEdit, self.MondayEndTimeEdit),
            "Tuesday": (self.TuesdayCheckBox, self.TuesdayStartTimeEdit, self.TuesdayEndTimeEdit),
            "Wednesday": (self.WednesdayCheckBox, self.WednesdayStartTimeEdit, self.WednesdayEndTimeEdit),
            "Thursday": (self.ThursdayCheckBox, self.ThursdayStartTimeEdit, self.ThursdayEndTimeEdit),
            "Friday": (self.FridayCheckBox, self.FridayStartTimeEdit, self.FridayEndTimeEdit),
            "Saturday": (self.SaturdayCheckBox, self.SaturdayStartTimeEdit, self.SaturdayEndTimeEdit),
            "Sunday": (self.SundayCheckBox, self.SundayStartTimeEdit, self.SundayEndTimeEdit),
        }

        # Disable all checkboxes and time edits so the screen is strictly read-only
        for cb, start_edit, end_edit in self.day_widgets.values():
            cb.setEnabled(False)
            start_edit.setEnabled(False)
            end_edit.setEnabled(False)

        self.load_schedule()
        self.EmployeeWorkingHoursBackButton.clicked.connect(self.go_back)

    def load_schedule(self):
        conn = get_db_connection()
        cursor = conn.cursor()

        for day_name, (cb, start_edit, end_edit) in self.day_widgets.items():
            cursor.execute(
                """
                select min(Start_time), max(End_time)
                from [Timeslot-Working_Hours]
                where Employee_CNIC = ? and [Day] = ?
                """,
                (self.employee_cnic, day_name),
            )
            row = cursor.fetchone()
            if row and row[0] is not None:
                cb.setChecked(True)
                start_parts = [int(x) for x in str(row[0]).split(":")[:2]]
                end_parts = [int(x) for x in str(row[1]).split(":")[:2]]
                start_edit.setTime(QTime(start_parts[0], start_parts[1]))
                end_edit.setTime(QTime(end_parts[0], end_parts[1]))

        conn.close()

    def go_back(self):
        self.previous_window.show()
        self.close()


# ==============================================================================
# UI SCREEN 13: CUSTOMER MAIN PAGE (FR 13)
# ==============================================================================
class CustomerMainWindow(QMainWindow):
    def __init__(self, customer_cnic, customer_name):
        super(CustomerMainWindow, self).__init__()
        uic.loadUi("Customer Main page.ui", self)
        self.customer_cnic = customer_cnic
        self.customer_name = customer_name

        self.CustomerServiceCatalogButton.clicked.connect(self.open_service_catalog)
        self.CustomerBookAppointmentButton.clicked.connect(self.open_book_appointment)
        self.CustomerSpecialDiscountsButton.clicked.connect(self.open_discounts)
        self.CustomerProfileButton.clicked.connect(self.open_profile)

    def open_service_catalog(self):
        self.catalog_win = CustomerServiceCatalogWindow(self.customer_cnic, self)
        self.catalog_win.show()
        self.hide()

    def open_book_appointment(self):
        self.book_win = BookAppointmentWindow(self.customer_cnic, self)
        self.book_win.show()
        self.hide()

    def open_discounts(self):
        self.disc_win = CustomerDiscountWindow(self)
        self.disc_win.show()
        self.hide()

    def open_profile(self):
        self.prof_win = ProfileWindow(self.customer_cnic, "Customer", self)
        self.prof_win.show()
        self.hide()


# ==============================================================================
# UI SCREEN 14: CUSTOMER SERVICE CATALOG (FR 14)
# ==============================================================================
class CustomerServiceCatalogWindow(QMainWindow):
    def __init__(self, customer_cnic, previous_window):
        super(CustomerServiceCatalogWindow, self).__init__()
        uic.loadUi("Customer Service Catalog.ui", self)
        self.customer_cnic = customer_cnic
        self.previous_window = previous_window

        self.populate_services()

        self.CustomerCatalogViewButton.clicked.connect(self.view_service_details)
        self.CustomerCatalogBookButton.clicked.connect(self.open_booking)
        self.CustomerCatalogBackButton.clicked.connect(self.go_back)

    def populate_services(self):
        """Loads S.No., Service Name, Price, and comma-separated Staff into table."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("select Service_Name, Price, Description from Service")
        services = cursor.fetchall()

        self.CustomerServiceTable.setRowCount(0)
        for row_idx, service in enumerate(services):
            service_name = service[0]
            price = service[1]

            # Fetch staff assigned to this service
            cursor.execute(
                """
                select Name from Employee
                where CNIC in (select Staff from [Employee-Service] where Service_Name = ?)
                """,
                (service_name,),
            )
            staff_names = ", ".join([r[0] for r in cursor.fetchall()])

            self.CustomerServiceTable.insertRow(row_idx)
            row_values = [str(row_idx + 1), str(service_name), str(price), staff_names]
            for col_idx, val in enumerate(row_values):
                item = QTableWidgetItem(val)
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.CustomerServiceTable.setItem(row_idx, col_idx, item)

        conn.close()
        self.CustomerServiceTable.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

    def view_service_details(self):
        """Displays description of the selected service."""
        selected_row = self.CustomerServiceTable.currentRow()
        if selected_row < 0:
            show_message("Selection Required", "Please select a service first.")
            return

        service_name = self.CustomerServiceTable.item(selected_row, 1).text()
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "select Description from Service where Service_Name = ?", (service_name,)
        )
        desc_row = cursor.fetchone()
        conn.close()

        description = desc_row[0] if desc_row else "No description available."
        show_message(f"Service: {service_name}", description)

    def open_booking(self):
        """Passes the selected row's Service Name to BookAppointmentWindow."""
        selected_row = self.CustomerServiceTable.currentRow()
        if selected_row < 0:
            show_message("Selection Required", "Please select a service to book.")
            return

        selected_service = self.CustomerServiceTable.item(selected_row, 1).text()
        self.book_win = BookAppointmentWindow(self.customer_cnic, self, selected_service)
        self.book_win.show()
        self.hide()

    def go_back(self):
        self.previous_window.show()
        self.close()


# ==============================================================================
# UI SCREEN 15: BOOK AN APPOINTMENT (FR 15)
# ==============================================================================
class BookAppointmentWindow(QMainWindow):
    def __init__(self, customer_cnic, previous_window, preselected_service=None):
        super(BookAppointmentWindow, self).__init__()
        uic.loadUi("Book an Appointment.ui", self)
        self.customer_cnic = customer_cnic
        self.previous_window = previous_window

        # Set default date to today
        self.AppointmentDateEdit.setDate(QDate.currentDate())

        # Connect signals BEFORE populating dropdowns so Staff and Time load immediately
        self.AppointmentServiceCombo.currentIndexChanged.connect(self.load_staff_for_service)
        self.AppointmentStaffCombo.currentIndexChanged.connect(self.load_available_timeslots)
        self.AppointmentDateEdit.dateChanged.connect(self.load_available_timeslots)

        # Populate Services dropdown (defaults to first service)
        self.load_services_dropdown()

        # If opened from Service Catalog with a chosen service, select it (triggers staff reload)
        if preselected_service:
            self.AppointmentServiceCombo.setCurrentText(preselected_service)

        self.BookAppointmentConfirmButton.clicked.connect(self.confirm_booking)
        self.BookAppointmentCancelButton.clicked.connect(self.go_back)

    def load_services_dropdown(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("select Service_Name from Service")
        services = [row[0] for row in cursor.fetchall()]
        conn.close()

        self.AppointmentServiceCombo.clear()
        self.AppointmentServiceCombo.addItems(services)

    def load_staff_for_service(self):
        selected_service = self.AppointmentServiceCombo.currentText()
        if not selected_service:
            return

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            select CNIC, Name from Employee
            where CNIC in (select Staff from [Employee-Service] where Service_Name = ?)
            """,
            (selected_service,),
        )
        staff_rows = cursor.fetchall()
        conn.close()

        self.AppointmentStaffCombo.clear()
        # Store CNIC as hidden itemData alongside visible Name
        for cnic, name in staff_rows:
            self.AppointmentStaffCombo.addItem(name, cnic)

    def load_available_timeslots(self):
        """Fetches working hour timeslots not yet booked for that staff & date."""
        employee_cnic = self.AppointmentStaffCombo.currentData()
        selected_date_str = self.AppointmentDateEdit.date().toString("yyyy-MM-dd")

        if not employee_cnic:
            self.AppointmentTimeCombo.clear()
            return

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            select Start_time, End_time
            from [Timeslot-Working_Hours]
            where Employee_CNIC = ?
              and Day = datename(weekday, ?)
              and Start_time not in (
                  select TimeIn from Appointment
                  where Employee_CNIC = ? and Date = ?
              )
            """,
            (employee_cnic, selected_date_str, employee_cnic, selected_date_str),
        )
        slots = cursor.fetchall()
        conn.close()

        self.AppointmentTimeCombo.clear()
        for start_t, end_t in slots:
            slot_label = f"{str(start_t)[:5]} - {str(end_t)[:5]}"
            self.AppointmentTimeCombo.addItem(slot_label, (str(start_t), str(end_t)))

    def confirm_booking(self):
        service_name = self.AppointmentServiceCombo.currentText()
        employee_cnic = self.AppointmentStaffCombo.currentData()
        selected_date_str = self.AppointmentDateEdit.date().toString("yyyy-MM-dd")
        time_pair = self.AppointmentTimeCombo.currentData()

        if not all([service_name, employee_cnic, time_pair]):
            show_message("Error", "Please select a valid service, staff member, and time slot.")
            return

        start_time, end_time = time_pair

        conn = get_db_connection()
        cursor = conn.cursor()

        # Prevent duplicate booking on the same date/slot
        cursor.execute(
            """
            select 1 from Appointment
            where Customer_CNIC = ? and Employee_CNIC = ? and Date = ? and TimeIn = ?
            """,
            (self.customer_cnic, employee_cnic, selected_date_str, start_time),
        )
        if cursor.fetchone():
            conn.close()
            show_message("Booking Error", "You already have this slot booked.")
            return

        cursor.execute(
            """
            insert into Appointment (Date, TimeIn, TimeOut, Customer_CNIC, Employee_CNIC, Service_Name)
            values (?, ?, ?, ?, ?, ?)
            """,
            (
                selected_date_str,
                start_time,
                end_time,
                self.customer_cnic,
                employee_cnic,
                service_name,
            ),
        )
        conn.commit()
        conn.close()

        show_message("Confirmed", "Your appointment has been booked!")
        self.go_back()

    def go_back(self):
        self.previous_window.show()
        self.close()
        

# ==============================================================================
# UI SCREEN 16: CUSTOMER DISCOUNT VIEW (FR 16)
# ==============================================================================
class CustomerDiscountWindow(QMainWindow):
    def __init__(self, previous_window):
        super(CustomerDiscountWindow, self).__init__()
        uic.loadUi("Customer Discount Page.ui", self)
        self.previous_window = previous_window

        self.load_active_discounts()
        self.CustomerDiscountBackButton.clicked.connect(self.go_back)

    def load_active_discounts(self):
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            select Service_Name,
                   (select Price from Service where Service_Name = Discount.Service_Name) as Original_Price,
                   Discount,
                   Discounted_Price,
                   [From],
                   Till
            from Discount
            where cast(getdate() as date) between [From] and Till
            """
        )
        rows = cursor.fetchall()
        conn.close()

        self.CustomerDiscountTable.setRowCount(0)
        for row_idx, row_data in enumerate(rows):
            self.CustomerDiscountTable.insertRow(row_idx)
            for col_idx, val in enumerate(row_data):
                item = QTableWidgetItem(str(val))
                item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                self.CustomerDiscountTable.setItem(row_idx, col_idx, item)

        self.CustomerDiscountTable.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

    def go_back(self):
        self.previous_window.show()
        self.close()

def main():
    app = QApplication(sys.argv)
    window = LoginWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()