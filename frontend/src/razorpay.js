import {api} from './api';

const SCRIPT='https://checkout.razorpay.com/v1/checkout.js';
let loading;

function loadCheckout() {
 if(window.Razorpay) return Promise.resolve();
 loading ||= new Promise((resolve,reject)=>{
  const tag=document.createElement('script');
  tag.src=SCRIPT;
  tag.onload=resolve;
  tag.onerror=()=>{loading=null;tag.remove();reject(new Error('Razorpay could not be loaded. Check your connection and try again.'));};
  document.head.append(tag);
 });
 return loading;
}

// Opens Razorpay Checkout. Resolves with the booking once the server has verified the
// payment, or with null if the user closes the window without paying.
export async function pay(checkout) {
 await loadCheckout();
 return new Promise((resolve,reject)=>{
  const seconds=Math.floor((new Date(checkout.expires_at)-Date.now())/1000);
  new window.Razorpay({
   key:checkout.key, order_id:checkout.order_id, amount:checkout.amount, currency:checkout.currency,
   name:'Ahoum', description:checkout.description, prefill:{name:checkout.name}, theme:{color:'#234d3d'},
   timeout:Math.max(60,seconds),
   handler:result=>api('/payments/verify/',{method:'POST',body:JSON.stringify({
    razorpay_order_id:result.razorpay_order_id, razorpay_payment_id:result.razorpay_payment_id,
    razorpay_signature:result.razorpay_signature})}).then(resolve,()=>reject(new Error(
     'We could not confirm your payment yet. Do not pay again: choose Book now to check its status.'))),
   modal:{ondismiss:()=>resolve(null)},
  }).open();
 });
}
