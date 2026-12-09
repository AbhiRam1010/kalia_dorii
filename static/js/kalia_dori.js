/* KALIA DORI — Storefront Interactions */

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(';').shift();
  return '';
}

function showToast(message) {
  let toast = document.getElementById('kd-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'kd-toast';
    toast.className = 'kd-toast';
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.classList.add('show');
  setTimeout(() => toast.classList.remove('show'), 3200);
}

document.addEventListener('DOMContentLoaded', () => {
  // Mobile menu toggle
  const menuBtn = document.getElementById('mobile-menu-btn');
  const drawer = document.getElementById('mobile-drawer');
  if (menuBtn && drawer) {
    menuBtn.addEventListener('click', () => drawer.classList.toggle('open'));
  }

  // Quick Add to Bag on Product Cards & PDP
  document.querySelectorAll('[data-add-to-cart]').forEach((btn) => {
    btn.addEventListener('click', async (e) => {
      e.preventDefault();
      const variantId = btn.dataset.variantId;
      const qtyInput = document.getElementById('pdp-qty');
      const quantity = qtyInput ? parseInt(qtyInput.value || '1', 10) : 1;
      const buyNow = btn.dataset.buyNow === 'true';
      if (!variantId) {
        showToast('Please select an available variant.');
        return;
      }
      try {
        const res = await fetch('/cart/add/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),
            'X-Requested-With': 'XMLHttpRequest',
          },
          body: JSON.stringify({ variant_id: variantId, quantity }),
        });
        const data = await res.json();
        if (!res.ok || !data.success) {
          showToast(data.message || 'Unable to add item to bag.');
          return;
        }
        document.querySelectorAll('[data-cart-count]').forEach((el) => {
          el.textContent = data.item_count;
        });
        if (buyNow) {
          window.location.href = '/orders/checkout/';
        } else {
          showToast(data.message || 'Added to your KALIA DORI bag.');
        }
      } catch (err) {
        showToast('Network error. Please try again.');
      }
    });
  });

  // Wishlist Toggle
  document.querySelectorAll('[data-wishlist-toggle]').forEach((btn) => {
    btn.addEventListener('click', async (e) => {
      e.preventDefault();
      const productId = btn.dataset.productId;
      try {
        const res = await fetch('/shop/wishlist/toggle/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),
            'X-Requested-With': 'XMLHttpRequest',
          },
          body: JSON.stringify({ product_id: productId }),
        });
        if (res.status === 401) {
          window.location.href = '/accounts/login/?next=' + encodeURIComponent(window.location.pathname);
          return;
        }
        const data = await res.json();
        if (data.success) {
          btn.classList.toggle('active', data.in_wishlist);
          const countEl = document.querySelector('[data-wishlist-count]');
          if (countEl && data.wishlist_count !== undefined) {
            countEl.textContent = data.wishlist_count;
          }
          showToast(data.message);
        }
      } catch (err) {
        showToast('Could not update wishlist.');
      }
    });
  });

  // Newsletter Subscription
  const newsletterForm = document.getElementById('newsletter-form');
  if (newsletterForm) {
    newsletterForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const formData = new FormData(newsletterForm);
      try {
        const res = await fetch(newsletterForm.action, {
          method: 'POST',
          headers: {
            'X-CSRFToken': getCookie('csrftoken'),
            'X-Requested-With': 'XMLHttpRequest',
          },
          body: formData,
        });
        const data = await res.json();
        showToast(data.message || 'Thank you for subscribing.');
        if (data.success) newsletterForm.reset();
      } catch (err) {
        showToast('Subscription failed. Please try again.');
      }
    });
  }

  // PDP Image Gallery + Zoom
  const mainImgWrap = document.getElementById('pdp-main-img-wrap');
  const mainImg = document.getElementById('pdp-main-img');
  if (mainImgWrap && mainImg) {
    mainImgWrap.addEventListener('click', () => {
      mainImgWrap.classList.toggle('zoomed');
    });
    mainImgWrap.addEventListener('mousemove', (e) => {
      if (!mainImgWrap.classList.contains('zoomed')) return;
      const rect = mainImgWrap.getBoundingClientRect();
      const x = ((e.clientX - rect.left) / rect.width) * 100;
      const y = ((e.clientY - rect.top) / rect.height) * 100;
      mainImg.style.transformOrigin = `${x}% ${y}%`;
    });
    document.querySelectorAll('.pdp-thumb').forEach((thumb) => {
      thumb.addEventListener('click', () => {
        document.querySelectorAll('.pdp-thumb').forEach((t) => t.classList.remove('active'));
        thumb.classList.add('active');
        mainImg.src = thumb.dataset.fullUrl;
      });
    });
  }
});
