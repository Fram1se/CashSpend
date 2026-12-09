from django.urls import path
from .views import SummaryView, ByCategoryView

urlpatterns = [
    path('summary/', SummaryView.as_view()),
    path('by-category/', ByCategoryView.as_view()),
]