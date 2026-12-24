create table raw as select * from read_csv('data/orders.csv',types={'created_at':'VARCHAR'});
create table d as select * from raw qualify row_number() over(partition by order_id order by source_system,city)=1;
create table a as from 'data/experiment_assignment.csv';
create table s as from 'data/stores.csv';
create table orders as
with t as (select *,created_at::timestamp + if(ends_with(created_at,'Z'),interval '330 minutes', interval '0 minutes') as ist from d where status='DELIVERED' and not is_test),
r as (select replace(order_id,'-R','') order_id,-sum(gmv) refund from d where status='REFUNDED' and not is_test group by 1)
select t.* exclude(city),s.city,night_enabled,experiment_group arm,ist::date dt,hour(ist) hr,if(hr<4,'Night','Day') band,
floor((dt-date '2026-09-28')/7)::int+1 wk,coalesce(r.refund,0) refunded, delivered_minutes<=promised_minutes timely,
.22*(gmv-discount)+delivery_fee revenue,rider_cost_per_order rider,revenue-rider-7 variable_cm
from t join s using(store_id) join a using(customer_id) left join r using(order_id)
join 'data/cost_rider_by_hour.csv' c on hour(ist)=c.hour;
create table post as from orders where wk>=1;
create table nights as
select city,store_id,dt,2300 fixed from s cross join (select unnest(generate_series(date '2026-09-28',date '2026-11-22',interval '1 day'))::date dt)
where night_enabled;
create table users as
select a.customer_id,experiment_group arm,customers.city,
count(order_id) filter(wk<=0) pre, coalesce(sum(gmv) filter(wk<=0),0) spend,
count(order_id) filter(wk>0 and hr>=4) daytime,
count(order_id) filter(wk>0 and hr<4) n,
(n>0)::int converted, coalesce(sum(gmv) filter(wk>0 and hr<4),0) sales,
coalesce(sum(variable_cm) filter(wk>0 and hr<4),0) profit,
coalesce(sum(variable_cm) filter(wk>0),0) total_cm,
count(order_id) filter(wk=1 and hr<4) w1,
count(order_id) filter(wk=2 and hr<4) w2,
count(order_id) filter(wk=3 and hr<4) w3,
count(order_id) filter(wk=4 and hr<4) w4,
count(order_id) filter(wk=5 and hr<4) w5,
count(order_id) filter(wk=6 and hr<4) w6,
count(order_id) filter(wk=7 and hr<4) w7,
count(order_id) filter(wk=8 and hr<4) w8,
from a join 'data/customers.csv' customers using(customer_id) left join orders using(customer_id) group by all;
create table ledger as
select coalesce(p.city,f.city) city,coalesce(p.store_id,f.store_id) store_id,coalesce(p.dt,f.dt) dt,
coalesce(band,'Night') band,coalesce(arm,'Idle') arm,customer_id,order_id,gmv,discount,delivery_fee,revenue,rider,variable_cm,refunded,timely,
coalesce(fixed/greatest(1,count(order_id) over(partition by f.store_id,f.dt)),0) cost
from post p full join nights f on p.dt=f.dt and p.store_id=f.store_id and p.hr<4;
