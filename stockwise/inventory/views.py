from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Count, DecimalField, ExpressionWrapper, F, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.db import transaction

from .decorators import admin_required, staff_required
from .models import Category, Product, StockTransaction

# A product with this many units (or fewer) is "low stock"
LOW_STOCK_LIMIT = 10

# Login protection: 5 wrong passwords locks that username on that device for 5 minutes
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_SECONDS = 300


def stock_status(quantity):
    """Return 'out', 'low' or 'ok' for a given quantity."""
    if quantity <= 0:
        return 'out'
    if quantity <= LOW_STOCK_LIMIT:
        return 'low'
    return 'ok'


# ---------------------------------------------------------------
# DASHBOARD  (any signed-in user)
# ---------------------------------------------------------------
@login_required
def dashboard(request):
    products = Product.objects.select_related('category')

    total_products = products.count()
    total_categories = Category.objects.count()

    # Inventory value = sum of (price x quantity) for every product
    value_expr = ExpressionWrapper(
        F('price') * F('quantity'),
        output_field=DecimalField(max_digits=16, decimal_places=2),
    )
    total_value = products.aggregate(total=Sum(value_expr))['total'] or 0

    out_count = products.filter(quantity__lte=0).count()
    low_count = products.filter(quantity__gt=0, quantity__lte=LOW_STOCK_LIMIT).count()
    healthy_count = total_products - out_count - low_count

    # Percentages for the stock health bar
    if total_products:
        healthy_pct = round(healthy_count * 100 / total_products)
        low_pct = round(low_count * 100 / total_products)
        out_pct = max(0, 100 - healthy_pct - low_pct)
    else:
        healthy_pct = low_pct = out_pct = 0

    low_stock_products = products.filter(
        quantity__gt=0, quantity__lte=LOW_STOCK_LIMIT
    ).order_by('quantity')[:6]
    out_of_stock_products = products.filter(quantity__lte=0).order_by('name')[:6]
    recent_products = products.order_by('-id')[:6]

    # Top 5 products by stock value (price x quantity)
    top_value_products = list(products.annotate(stock_value=value_expr).order_by('-stock_value')[:5])
    max_value = top_value_products[0].stock_value if top_value_products else 0
    for p in top_value_products:
        p.share = int(p.stock_value * 100 / max_value) if max_value else 0

    # Add status to recent products so we can show a badge
    recent_products = list(recent_products)
    for p in recent_products:
        p.status = stock_status(p.quantity)

    # Data for the category chart
    categories = Category.objects.annotate(product_count=Count('product')).order_by('-product_count')
    chart_labels = [c.name for c in categories]
    chart_values = [c.product_count for c in categories]
        # Last 6 stock movements for the activity panel
    recent_moves = StockTransaction.objects.select_related('product', 'created_by')[:6]

    context = {
        'total_products': total_products,
        'total_categories': total_categories,
        'total_value': total_value,
        'low_count': low_count,
        'out_count': out_count,
        'healthy_count': healthy_count,
        'healthy_pct': healthy_pct,
        'low_pct': low_pct,
        'out_pct': out_pct,
        'low_stock_products': low_stock_products,
        'out_of_stock_products': out_of_stock_products,
        'recent_products': recent_products,
        'top_value_products': top_value_products,
        'chart_labels': chart_labels,
        'chart_values': chart_values,
        'low_limit': LOW_STOCK_LIMIT,
        'recent_moves': recent_moves,
    }
    return render(request, 'inventory/dashboard.html', context)


# ---------------------------------------------------------------
# PRODUCTS
# ---------------------------------------------------------------
@login_required
def product_list(request):
    query = request.GET.get('q', '').strip()
    category_id = request.GET.get('category', '')
    status = request.GET.get('status', '')
    sort = request.GET.get('sort', '-id')

    products = Product.objects.select_related('category')

    # Search by name
    if query:
        products = products.filter(name__icontains=query)

    # Filter by category
    if category_id.isdigit():
        products = products.filter(category_id=int(category_id))

    # Filter by stock status
    if status == 'out':
        products = products.filter(quantity__lte=0)
    elif status == 'low':
        products = products.filter(quantity__gt=0, quantity__lte=LOW_STOCK_LIMIT)
    elif status == 'ok':
        products = products.filter(quantity__gt=LOW_STOCK_LIMIT)

    # Sorting (only allow known values)
    allowed_sorts = ['name', '-name', 'price', '-price', 'quantity', '-quantity', '-id']
    if sort not in allowed_sorts:
        sort = '-id'
    products = products.order_by(sort)

    # Pagination: 10 products per page
    paginator = Paginator(products, 10)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Add status + bar width to each product on this page
    for p in page_obj:
        p.status = stock_status(p.quantity)
        p.level = min(100, p.quantity * 100 // (LOW_STOCK_LIMIT * 3)) if p.quantity > 0 else 0

    # Keep the filters when the user clicks a page number
    params = request.GET.copy()
    params.pop('page', None)

    context = {
        'page_obj': page_obj,
        'categories': Category.objects.all().order_by('name'),
        'query': query,
        'selected_category': category_id,
        'selected_status': status,
        'selected_sort': sort,
        'querystring': params.urlencode(),
        'total_found': paginator.count,
    }
    return render(request, 'inventory/index.html', context)


def validate_product(request):
    """Read the product form and check every field.
    This is a helper (not a page), so it has NO decorator.
    Returns: form (what the user typed), errors (dict), cleaned (safe values)."""
    form = {
        'name': request.POST.get('name', '').strip(),
        'category': request.POST.get('category', ''),
        'price': request.POST.get('price', '').strip(),
        'quantity': request.POST.get('quantity', '').strip(),
        'description': request.POST.get('description', '').strip(),
    }
    errors = {}
    cleaned = {}

    # Name
    if not form['name']:
        errors['name'] = 'Enter a product name.'
    elif len(form['name']) > 150:
        errors['name'] = 'Product name must be 150 characters or fewer.'
    else:
        cleaned['name'] = form['name']

    # Category
    category = None
    if form['category'].isdigit():
        category = Category.objects.filter(id=int(form['category'])).first()
    if category is None:
        errors['category'] = 'Choose a category.'
    else:
        cleaned['category'] = category

    # Price
    try:
        price = Decimal(form['price'])
        if not price.is_finite() or price < 0:
            errors['price'] = 'Price cannot be negative.'
        elif price > Decimal('99999999.99'):
            errors['price'] = 'Price is too large.'
        else:
            cleaned['price'] = price.quantize(Decimal('0.01'))
    except (InvalidOperation, ValueError):
        errors['price'] = 'Enter a valid price, for example 499.99.'

    # Quantity
    try:
        quantity = int(form['quantity'])
        if quantity < 0:
            errors['quantity'] = 'Quantity cannot be negative.'
        elif quantity > 2000000000:
            errors['quantity'] = 'Quantity is too large.'
        else:
            cleaned['quantity'] = quantity
    except ValueError:
        errors['quantity'] = 'Enter a whole number, for example 25.'

    cleaned['description'] = form['description']
    return form, errors, cleaned


@staff_required
def product_add(request):
    categories = Category.objects.all().order_by('name')

    if not categories.exists():
        messages.warning(request, 'Create a category first, then add products to it.')
        return redirect('category_list')

    if request.method == 'POST':
        form, errors, cleaned = validate_product(request)
        if not errors:
            with transaction.atomic():
                product = Product.objects.create(**cleaned)
                # Record the starting stock in the history
                if product.quantity > 0:
                    StockTransaction.objects.create(
                        product=product,
                        transaction_type=StockTransaction.STOCK_IN,
                        quantity=product.quantity,
                        quantity_after=product.quantity,
                        note='Opening stock',
                        created_by=request.user,
                    )
            messages.success(request, f'"{product.name}" was added.')
            return redirect('product_list')
    else:
        form = {'name': '', 'category': '', 'price': '', 'quantity': '0', 'description': ''}
        errors = {}

    return render(request, 'inventory/product_form.html', {
        'form': form, 'errors': errors, 'categories': categories,
        'page_title': 'Add product', 'button_label': 'Save product',
    })


@staff_required
def product_edit(request, id):
    product = get_object_or_404(Product, id=id)
    categories = Category.objects.all().order_by('name')

    if request.method == 'POST':
        form, errors, cleaned = validate_product(request)
        if not errors:
            with transaction.atomic():
                # Lock the row so two people cannot change it at the same moment
                product = Product.objects.select_for_update().get(id=product.id)
                old_quantity = product.quantity

                product.name = cleaned['name']
                product.category = cleaned['category']
                product.price = cleaned['price']
                product.quantity = cleaned['quantity']
                product.description = cleaned['description']
                product.save()

                # If the quantity changed here, record it in the history too
                change = product.quantity - old_quantity
                if change != 0:
                    StockTransaction.objects.create(
                        product=product,
                        transaction_type=StockTransaction.STOCK_IN if change > 0 else StockTransaction.STOCK_OUT,
                        quantity=abs(change),
                        quantity_after=product.quantity,
                        note='Quantity changed while editing the product',
                        created_by=request.user,
                    )
            messages.success(request, f'"{product.name}" was updated.')
            return redirect('product_list')
    else:
        form = {
            'name': product.name,
            'category': str(product.category_id),
            'price': str(product.price),
            'quantity': str(product.quantity),
            'description': product.description,
        }
        errors = {}

    return render(request, 'inventory/product_form.html', {
        'form': form, 'errors': errors, 'categories': categories,
        'product': product,
        'page_title': 'Edit product', 'button_label': 'Save changes',
    })

@admin_required          # only admins can delete
@require_POST
def product_delete(request, id):
    product = get_object_or_404(Product, id=id)
    name = product.name
    product.delete()
    messages.success(request, f'"{name}" was deleted.')
    return redirect('product_list')

# ---------------------------------------------------------------
# STOCK MOVEMENTS
# ---------------------------------------------------------------
@staff_required
def stock_adjust(request, id):
    product = get_object_or_404(Product, id=id)
    errors = {}

    # The buttons on other pages can open this page with ?type=in or ?type=out
    start_type = request.GET.get('type', 'in')
    form = {'type': start_type if start_type in ('in', 'out') else 'in', 'quantity': '', 'note': ''}

    if request.method == 'POST':
        form = {
            'type': request.POST.get('type', ''),
            'quantity': request.POST.get('quantity', '').strip(),
            'note': request.POST.get('note', '').strip(),
        }

        if form['type'] not in ('in', 'out'):
            errors['type'] = 'Choose stock in or stock out.'

        qty = 0
        try:
            qty = int(form['quantity'])
            if qty <= 0:
                errors['quantity'] = 'Enter a quantity greater than 0.'
            elif qty > 1000000:
                errors['quantity'] = 'That is too many units for one movement.'
        except ValueError:
            errors['quantity'] = 'Enter a whole number, for example 10.'

        if len(form['note']) > 200:
            errors['note'] = 'Note must be 200 characters or fewer.'

        if not errors:
            with transaction.atomic():
                # Lock the row, then check the stock that is really there right now
                locked = Product.objects.select_for_update().get(id=product.id)

                if form['type'] == 'out' and qty > locked.quantity:
                    errors['quantity'] = f'Only {locked.quantity} in stock, so you cannot remove {qty}.'
                elif form['type'] == 'in' and locked.quantity + qty > 2000000000:
                    errors['quantity'] = 'That would make the stock level too large.'
                else:
                    if form['type'] == 'in':
                        locked.quantity += qty
                        kind = StockTransaction.STOCK_IN
                        verb = 'Added'
                    else:
                        locked.quantity -= qty
                        kind = StockTransaction.STOCK_OUT
                        verb = 'Removed'
                    locked.save(update_fields=['quantity'])

                    StockTransaction.objects.create(
                        product=locked,
                        transaction_type=kind,
                        quantity=qty,
                        quantity_after=locked.quantity,
                        note=form['note'],
                        created_by=request.user,
                    )
                    messages.success(
                        request,
                        f'{verb} {qty} unit{"s" if qty != 1 else ""} for "{locked.name}". New stock: {locked.quantity}.'
                    )
                    return redirect('product_list')

            # Only reached when there was an error: show the real current stock
            product.refresh_from_db()

    return render(request, 'inventory/stock_adjust.html', {
        'product': product,
        'status': stock_status(product.quantity),
        'form': form,
        'errors': errors,
        'history': product.transactions.select_related('created_by')[:8],
    })


@login_required
def stock_history(request):
    query = request.GET.get('q', '').strip()
    kind = request.GET.get('type', '')

    moves = StockTransaction.objects.select_related('product', 'created_by')

    if query:
        moves = moves.filter(product__name__icontains=query)
    if kind in ('IN', 'OUT'):
        moves = moves.filter(transaction_type=kind)

    paginator = Paginator(moves, 15)
    page_obj = paginator.get_page(request.GET.get('page'))

    # Keep the filters when the user clicks a page number
    params = request.GET.copy()
    params.pop('page', None)

    return render(request, 'inventory/history.html', {
        'page_obj': page_obj,
        'query': query,
        'selected_type': kind,
        'querystring': params.urlencode(),
        'total_found': paginator.count,
    })

# ---------------------------------------------------------------
# CATEGORIES
# ---------------------------------------------------------------
@login_required
def category_list(request):
    # Adding a category happens on this same page (staff only)
    if request.method == 'POST':
        if not request.user.is_staff:
            messages.error(request, 'You need staff access to do that.')
            return redirect('category_list')

        name = request.POST.get('name', '').strip()
        if not name:
            messages.error(request, 'Enter a category name.')
        elif len(name) > 100:
            messages.error(request, 'Category name must be 100 characters or fewer.')
        elif Category.objects.filter(name__iexact=name).exists():
            messages.error(request, f'"{name}" already exists.')
        else:
            Category.objects.create(name=name)
            messages.success(request, f'Category "{name}" was added.')
        return redirect('category_list')

    categories = Category.objects.annotate(product_count=Count('product')).order_by('name')
    return render(request, 'inventory/category_list.html', {'categories': categories})


@staff_required
@require_POST
def category_edit(request, id):
    category = get_object_or_404(Category, id=id)
    name = request.POST.get('name', '').strip()

    if not name:
        messages.error(request, 'Enter a category name.')
    elif len(name) > 100:
        messages.error(request, 'Category name must be 100 characters or fewer.')
    elif Category.objects.filter(name__iexact=name).exclude(id=category.id).exists():
        messages.error(request, f'"{name}" already exists.')
    else:
        category.name = name
        category.save()
        messages.success(request, f'Category renamed to "{name}".')
    return redirect('category_list')


@admin_required          # deleting a category also deletes its products, so admin only
@require_POST
def category_delete(request, id):
    category = get_object_or_404(Category, id=id)
    count = category.product_set.count()
    name = category.name
    category.delete()  # products in this category are deleted too (CASCADE)
    if count:
        messages.success(request, f'Category "{name}" and its {count} product(s) were deleted.')
    else:
        messages.success(request, f'Category "{name}" was deleted.')
    return redirect('category_list')


# ---------------------------------------------------------------
# AUTHENTICATION
# ---------------------------------------------------------------
def login_view(request):
    # Already signed in? Go to the dashboard.
    if request.user.is_authenticated:
        return redirect('dashboard')

    next_url = request.POST.get('next') or request.GET.get('next', '')
    error = ''
    username = ''

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        # Count failed attempts per device + username
        ip = request.META.get('REMOTE_ADDR', 'unknown')
        key = f'login_fail:{ip}:{username.lower()}'
        attempts = cache.get(key, 0)

        if attempts >= MAX_LOGIN_ATTEMPTS:
            error = 'Too many failed attempts. Try again in 5 minutes.'
        else:
            user = authenticate(request, username=username, password=password)

            if user is not None:
                cache.delete(key)
                login(request, user)
                messages.success(request, f'Welcome back, {user.username}.')
                # Only follow "next" if it points to this site (safe redirect)
                if next_url and url_has_allowed_host_and_scheme(
                    next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
                ):
                    return redirect(next_url)
                return redirect('dashboard')

            cache.set(key, attempts + 1, LOCKOUT_SECONDS)
            error = 'Incorrect username or password.'

    return render(request, 'inventory/login.html', {
        'error': error, 'username': username, 'next': next_url,
    })


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    # An admin can close sign-ups by setting ALLOW_REGISTRATION = False in settings.py
    if not getattr(settings, 'ALLOW_REGISTRATION', True):
        messages.error(request, 'Registration is closed. Ask an admin for an account.')
        return redirect('login')

    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()  # new users are viewers (not staff)
            login(request, user)
            messages.success(request, f'Your account was created. Welcome, {user.username}.')
            return redirect('dashboard')
    else:
        form = UserCreationForm()

    # Add Bootstrap classes to every field (red border when it has an error)
    for name, field in form.fields.items():
        css = 'form-control'
        if form.errors.get(name):
            css += ' is-invalid'
        field.widget.attrs['class'] = css

    return render(request, 'inventory/register.html', {'form': form})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been signed out.')
    return redirect('login')