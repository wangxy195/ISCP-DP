import type {Component} from 'vue'
import {defineStore} from 'pinia'
import {Products} from '../features/catalog/Products'
import {Mapping} from '../features/catalog/Mapping'
import {Imports} from '../features/catalog/Imports'
import {Approval} from '../features/catalog/Approval'
import {Reports} from '../features/catalog/Reports'
import {Reviews} from '../features/workflow/Reviews'
import * as planning from '../features/workflow/PlanningWorkspace'

export const groups = ['产品与市场','计划配置','发布与治理']
function page(group:number,key:string,label:string,component:Component) {
  return {group:groups[group],key,label,component}
}
export const pages = [
  page(0,'products','产品查询',Products),
  page(0,'mapping','路径与替代',Mapping),
  page(0,'sales','区域与可售',planning.Sales),
  page(0,'channels','渠道归属',planning.Channels),
  page(0,'customers','客户层级',planning.Customers),
  page(0,'demand','需求计量',planning.Demand),
  page(1,'calendar','BU 日历',planning.Calendar),
  page(1,'cycle','周月节奏',planning.Cycle),
  page(1,'freeze','版本冻结',planning.Freeze),
  page(1,'templates','BU 模板',planning.Templates),
  page(1,'submission','提报层级',planning.Submission),
  page(1,'handover','岗位交接',planning.Handover),
  page(2,'imports','文件预检',Imports),
  page(2,'approval','复核与发布',Approval),
  page(2,'comparison','版本比较',planning.Comparison),
  page(2,'reports','追溯与报表',Reports),
  page(2,'audit','业务审计',planning.BusinessAudit),
  page(2,'quality','主数据校验',planning.MasterQuality),
  page(2,'editor','演示审批',Reviews)
]
export const useNavigation = defineStore('navigation',{
  state:()=>({open:window.innerWidth>850})
})
