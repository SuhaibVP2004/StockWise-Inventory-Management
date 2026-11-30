# StockWise – Inventory Management System

A simple and practical inventory management web application built with Django and MySQL to make product and stock management easier.

StockWise helps users manage products, organize categories, monitor stock levels, and keep track of stock movements through a clean and user-friendly interface.

## Features

- **User Authentication** – User registration and login.
- **Dashboard** – View important inventory information in one place.
- **Product Management** – Add, view, update, and delete products.
- **Category Management** – Organize products into categories.
- **Stock Management** – Manage stock adjustments and quantities.
- **Transaction History** – Track stock-in and stock-out activities.
- **Search and Filtering** – Find products and manage inventory efficiently.
- **Role-Based Access** – Support different user access levels.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Django | Web framework |
| MySQL | Database |
| HTML5 | Page structure |
| CSS3 | Styling |
| Bootstrap | Responsive design |
| JavaScript | Frontend interactions |

## Project Structure

```text
StockWise/
│
├── myenv/
├── .env
├── .gitignore
├── requirements.txt
├── README.md
│
└── stockwise/
    ├── manage.py
    ├── stockwise/
    │   ├── settings.py
    │   ├── urls.py
    │   └── wsgi.py
    │
    └── inventory/
        ├── migrations/
        ├── templates/
        ├── static/
        ├── models.py
        ├── views.py
        ├── urls.py
        └── admin.py
```

## Getting Started

Follow these steps to run the project locally.

### 1. Clone the Repository

```bash
git clone https://github.com/SuhaibVP2004/StockWise-Inventory-Management.git
```

### 2. Navigate to the Project

```bash
cd StockWise-Inventory-Management
```

### 3. Create and Activate a Virtual Environment

```bash
python -m venv myenv
```

For Windows CMD:

```cmd
myenv\Scripts\activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

### 5. Configure Environment Variables

Create a `.env` file in the main project folder and add your own configuration:

```env
SECRET_KEY=your_django_secret_key
DEBUG=True

DB_NAME=stockwise_db
DB_USER=root
DB_PASSWORD=your_mysql_password
DB_HOST=localhost
DB_PORT=3306
```

Make sure MySQL Server is installed and running, and create a database named `stockwise_db`.

**Important:** Never upload your `.env` file or share your database credentials publicly.

### 6. Run Database Migrations

Navigate to the folder containing `manage.py`:

```bash
cd stockwise
```

Run:

```bash
python manage.py migrate
```

### 7. Create a Superuser

```bash
python manage.py createsuperuser
```

### 8. Start the Development Server

```bash
python manage.py runserver
```

Open your browser and visit:

```text
http://127.0.0.1:8000/
```

## Learning Outcomes

Through this project, I gained practical experience in:

- Developing web applications using Django.
- Connecting Django applications with MySQL.
- Implementing CRUD operations.
- Managing database models and relationships.
- Working with authentication and access control.
- Building responsive interfaces using Bootstrap.
- Using Git and GitHub for version control.

## Future Improvements

- Advanced inventory reports.
- Low-stock notifications.
- Data export functionality.
- Deployment to a production environment.

## Author

**Suhaib V P**

Python Full Stack Developer

- GitHub: https://github.com/SuhaibVP2004
- LinkedIn: https://linkedin.com/in/suhaibvp2004
- Portfolio: https://myportfolio-swart-ten-12.vercel.app

---

Developed as a practical project to strengthen my skills in Python full-stack web development.
