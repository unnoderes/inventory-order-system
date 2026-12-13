import { NavLink, Route, Routes } from 'react-router-dom';
import ProductList from './pages/ProductList';
import ProductForm from './pages/ProductForm';
import OrderList from './pages/OrderList';
import OrderDetail from './pages/OrderDetail';
import CreateOrder from './pages/CreateOrder';

export default function App() {
  return (
    <>
      <nav>
        <span className="brand">Inventory System</span>
        <NavLink to="/products">Products</NavLink>
        <NavLink to="/products/new">New Product</NavLink>
        <NavLink to="/orders">Orders</NavLink>
        <NavLink to="/orders/new">New Order</NavLink>
      </nav>
      <div className="container">
        <Routes>
          <Route path="/" element={<ProductList />} />
          <Route path="/products" element={<ProductList />} />
          <Route path="/products/new" element={<ProductForm />} />
          <Route path="/products/:id/edit" element={<ProductForm />} />
          <Route path="/orders" element={<OrderList />} />
          <Route path="/orders/new" element={<CreateOrder />} />
          <Route path="/orders/:id" element={<OrderDetail />} />
        </Routes>
      </div>
    </>
  );
}
