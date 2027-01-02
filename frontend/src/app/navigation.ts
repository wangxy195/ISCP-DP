import {Boxload} from '../features/DP-15/DP-15-001/boxload/Dp15001Page'
import {Largebidload} from '../features/DP-15/DP-15-002/largebidload/Dp15002Page'
import {Sourcing} from '../features/DP-02/DP-02-005/sourcing/Dp02005Page'
import {Lifecycle} from '../features/DP-02/DP-02-006/lifecycle/Dp02006Page'
import {Linkage} from '../features/DP-02/DP-02-007/linkage/Dp02007Page'
import {Cleaning} from '../features/DP-02/DP-02-008/cleaning/Dp02008Page'
import {Ledger} from '../features/DP-02/DP-02-009/ledger/Dp02009Page'
import {Attainment} from '../features/DP-02/DP-02-010/attainment/Dp02010Page'
import {Opportunity} from '../features/DP-03/DP-03-001/opportunity/Dp03001Page'
import {Largebid} from '../features/DP-03/DP-03-002/largebid/Dp03002Page'
import {Independent} from '../features/DP-02/DP-02-004/independent/Dp02004Page'
import {Orders} from '../features/DP-02/DP-02-001/orders/Dp02001Page'
import type {Component} from 'vue'
import {defineStore} from 'pinia'
import {Products} from '../features/DP-01/DP-01-001/product/Dp01001Products'
import {Mapping} from '../features/DP-01/DP-01-001/mapping/Dp01001Mapping'
import {Imports} from '../features/DP-01/DP-01-001/imports/Dp01001Imports'
import {Approval} from '../features/DP-01/DP-01-001/approval/Dp01001Approval'
import {Reports} from '../features/DP-01/DP-01-001/report/Dp01001Reports'
import {Reviews} from '../features/workflow/Reviews'

import {Sales} from '../features/DP-01/DP-01-002/salesregion/Dp01002Page'
import {Channels} from '../features/DP-01/DP-01-003/channel/Dp01003Page'
import {Customers} from '../features/DP-01/DP-01-004/customer/Dp01004Page'
import {Demand} from '../features/DP-01/DP-01-005/demand/Dp01005Page'
import {Handover} from '../features/DP-01/DP-01-009/handover/Dp01009Page'
import {Calendar} from '../features/DP-01/DP-01-012/calendar/Dp01012Page'
import {Cycle} from '../features/DP-01/DP-01-007/cycle/Dp01007Page'
import {Freeze} from '../features/DP-01/DP-01-008/freeze/Dp01008Page'
import {Templates} from '../features/DP-01/DP-01-013/template/Dp01013Page'
import {Submission} from '../features/DP-01/DP-01-011/submission/Dp01011Page'
import {Comparison} from '../features/DP-09/DP-09-001/comparison/Dp09001Page'
import {BusinessAudit} from '../features/DP-09/DP-09-005/businessaudit/Dp09005Page'
import {MasterQuality} from '../features/DP-10/DP-10-005/masterquality/Dp10005Page'
export const groups = ['产品与市场','计划配置','发布与治理','需求信号与历史','商机转预测','预测装载与滚动']
function page(group:number,key:string,label:string,component:Component) {
  return {group:groups[group],key,label,component}
}
export const pages = [
  page(0,'products','产品查询',Products),
  page(0,'mapping','路径与替代',Mapping),
  page(0,'sales','区域与可售',Sales),
  page(0,'channels','渠道归属',Channels),
  page(0,'customers','客户层级',Customers),
  page(0,'demand','需求计量',Demand),
  page(1,'calendar','BU 日历',Calendar),
  page(1,'cycle','周月节奏',Cycle),
  page(1,'freeze','版本冻结',Freeze),
  page(1,'templates','BU 模板',Templates),
  page(1,'submission','提报层级',Submission),
  page(1,'handover','岗位交接',Handover),
  page(2,'imports','文件预检',Imports),
  page(2,'approval','复核与发布',Approval),
  page(2,'comparison','版本比较',Comparison),
  page(2,'reports','追溯与报表',Reports),
  page(2,'audit','业务审计',BusinessAudit),
  page(2,'quality','主数据校验',MasterQuality),
  page(3,'orders','订单与出货接入',Orders),
  page(3,'independent','独立需求导入',Independent),
  page(3,'sourcing','外部供源信号接入',Sourcing),
  page(3,'lifecycle','生命周期接入',Lifecycle),
  page(3,'linkage','订单、出货与 POS 关联',Linkage),
  page(3,'cleaning','历史清洗与缺货标识',Cleaning),
  page(3,'ledger','多信号账本',Ledger),
  page(3,'attainment','客户预测与兑现率',Attainment),
  page(4,'opportunity','CRM商机加权与交付分期',Opportunity),
  page(4,'largebid','大单转预测及转单追踪',Largebid),
  page(5,'boxload','Box Forecast整机装载',Boxload),
  page(5,'largebidload','Large-Bid指定厂装载',Largebidload),
  page(2,'editor','演示审批',Reviews)
]
export const useNavigation = defineStore('navigation',{
  state:()=>({open:window.innerWidth>850})
})
