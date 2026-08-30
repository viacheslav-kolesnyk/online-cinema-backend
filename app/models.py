# Import every model file here to force SQLAlchemy registry discoverability
from app.auth.models import User, UserGroup, UserProfile, ActivationToken, PasswordResetToken, RefreshToken
from app.movies.models import Movie, Genre, Star, Director, Certification, MovieInteraction, Comment, Favorite
from app.cart.models import Cart, CartItem
from app.orders.models import Order, OrderItem
from app.payments.models import Payment, PaymentItem
