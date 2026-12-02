from django.urls import path
from . import views
app_name = 'shop'
urlpatterns = [path('<int:year>/', views.catalog, name='catalog'), path('<int:year>/buy/<int:item_id>/', views.purchase, name='purchase')]

urlpatterns += [path("<int:year>/use/<int:purchase_id>/", views.activate, name="activate")]

urlpatterns += [path("coal/<int:use_id>/acknowledge/", views.acknowledge_coal, name="acknowledge_coal")]
