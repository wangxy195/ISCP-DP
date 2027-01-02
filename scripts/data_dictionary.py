"""Document physical PostgreSQL tables, constraints, defaults, indexes and references."""
from collections import defaultdict
from pathlib import Path
import psycopg

root=Path(__file__).resolve().parents[1]
domains=dict(largebidload='DP-15-002 Large-Bid指定厂装载',boxload='DP-15-001 Box Forecast整机装载',largebid='DP-03-002 大单转预测及转单追踪',opportunity='DP-03-001 CRM商机加权与交付分期',attainment='DP-02-010 客户预测与兑现率',ledger='DP-02-009 多信号账本',cleaning='DP-02-008 历史清洗与缺货标识',linkage='DP-02-007 订单、出货与 POS 关联',lifecycle='DP-02-006 生命周期接入',sourcing='DP-02-005 外部供源信号',independent='DP-02-004 独立需求导入',orders='DP-02-001 订单与出货接入',market='DP-01-002 区域与可售',channel='DP-01-003 渠道',customer='DP-01-004 客户',
    demand='DP-01-005 计量',handover='DP-01-009 岗位',calendar='DP-01-012 日历',cycle='DP-01-007 节奏',
    freeze='DP-01-008 冻结',template='DP-01-013 模板',submission='DP-01-011 提报',comparison='DP-09-001 比较',
    audit='DP-09-005 业务审计',quality='DP-10-005 主数据校验')
domains['import']='DP-01-005 导入来源'
labels=dict(subgeo='SUBGEO',object_code='CTO或MTM对象编码',forecast_period='预测期间',cto_qty='CTO总量',mtm_qty='下属MTM构成量',product_level='声明计量层',load_id='装载号',load_mode='装载模式',included_ref='已含配置引用',box_total='整机暂存计量',project_id='项目编号',forecast_qty='项目预测',order_qty='订单量',bid_id='标段',conversion_line='转单行',cancel_qty='取消项目量',conversion_ref='转换引用',share_qty='分配量',owner_ref='项目负责人确认引用',consumption_ref='已发布预测的订单消耗引用',
 opportunity_id='商机编码',delivery_week='首交付周',remaining_qty='未转余额',win_rate='校准赢率',week_count='交付周数',
 project_ref='原始项目引用',stage_code='商机阶段',total_qty='原始商机量',converted_qty='已转订单量',order_ref='已转订单引用',large_order_ref='指定大单引用',
 close_date='预计成交日',offset_days='交付偏移天数',approved_shares='各周批准分期比例，空数组代表等分',target_period='目标期',lead_time='提前期编码',due_qty='到期原报',next_qty='下期原报',due_date='目标到期日',closed_at='关账时间',
 channel_code='渠道编码',feed_code='信号来源编码',signal_day='信号日期',sold_qty='售出量',activated_qty='激活量',inventory_qty='库存量',inventory_at='库存有效时点',
 sku_code='SKU 编码',site_code='地点编码',history_day='历史日',raw_qty='原始关账量',stockout_flag='缺货标志',median_qty='送入核对的同类日中位数',
 evidence_ref='缺货证据引用',channel='渠道编码',actual_ref='关账实绩引用',phase_code='生命周期阶段',abnormal='异常日标识',order_line='订单行编码',shipment_line='发运行编码',pos_ref='零售流水编码',pos_qty='终端售出量原值',link_share='授权关联份额',region_code='区域编码',launch_date='上市日',lifecycle_node='区域波次节点',end_date='退市截止日（含）',evaluation_date='阶段判定日',
 approval_status='节点批准状态',replacement_product='替代产品编码',source_code='来源编码',candidate_plant='候选厂',supply_period='供源期间',plant='外部建议工厂',
 source_hint='外部供源建议比例原值',available_qty='外部可供量原值',source_line='业务来源行',product_code='产品编码',customer_code='客户编码',demand_week='需求周',
 old_qty='原版量',new_qty='新版量',derived='派生标志',parent_ref='派生父项',upstream='上游截面',unit='计量单位',cutoff='截面截止时间',order_no='订单号',line_no='订单行号',delivery_batch='交付批次',ordered_qty='订购量原值',shipped_qty='发运量原值',
 cancelled_qty='取消量原值',event_type='快照、修订、发运或冲销',change_seq='来源变更序号',shipment_id='唯一发运行',
 reversal_ref='被冲销来源行',updated_at='来源更新时间',received_at='来源接收时间',source_system='来源系统',source_id='来源标识',source_ref='来源引用',id='记录标识',row_id='行主键',parent_id='上级记录',position='集合内次序',
 version_id='版本标识',model='计划范围',bu='业务单元',tenant='租户',actor='操作人',rev='修订号',state='流程状态',
 region='功能分区及区域',role='角色',request_id='请求标识',sku='产品编码',editor='编辑人',reviewer='复核人',
 valid_from='生效日',valid_to='失效日（不含）',business_date='业务日期原值',source_hash='来源摘要',created='创建时刻',
 code='业务键',owner='责任人',value='条目值',quantity='数量或数量可见权限',day='业务日期',start='开始日期',end='结束日期',
 job='后台作业',report_id='报告标识',round='审批轮次',base='基线代次',idem='幂等键',target='目标系统',generation='发布代次',
 event_id='发布事件',status='执行状态',expires='到期时间',payload='消息内容',result='操作结果',evidence='检查证据',rows='报告行')
def purpose(schema,name):
    if schema=='planning':
        base=domains.get(name.split('_')[0],'跨功能版本与审批')
        return base+(' · 候选输入明细' if name.endswith('_line') else ' · 业务关系')
    if name.startswith(('mapping_','product_','resolution','fact_','consumer_','plan_')):
        return 'DP-01-001 产品、配置映射与发布'
    if name.startswith('master_'):return 'DP-10-005 共享主数据问题跟踪'
    if name.startswith('cycle_'):return 'DP-01-007 周月节奏'
    if name.startswith('report_'):return 'T10 与 S02 报表、导出'
    if name.startswith(('sale_','source_','version_')):return 'S02 共享来源与流程'
    return '平台基础、授权、审批和审计'

labels.update(plant_name='指定厂名称',eligible='具备制造资格',upstream_source='大单来源截面',largebid_total='大单总量',included_consensus='已含共识')
with psycopg.connect(host=str(root/'.runtime/postgres'),port=15432,user='dp_admin',dbname='dp_dev') as db:
    assert db.execute('show cluster_name').fetchone()[0]=='iscp_dp_local'
    rows=db.execute("""SELECT n.nspname,c.relname,a.attname,format_type(a.atttypid,a.atttypmod),
        a.attnotnull,coalesce(pg_get_expr(d.adbin,d.adrelid),CASE WHEN a.attidentity<>'' THEN 'IDENTITY' ELSE '' END)
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace JOIN pg_attribute a ON a.attrelid=c.oid
        LEFT JOIN pg_attrdef d ON d.adrelid=c.oid AND d.adnum=a.attnum
        WHERE n.nspname IN ('dp','planning') AND c.relkind='r' AND a.attnum>0 AND NOT a.attisdropped
        ORDER BY 1,2,a.attnum""").fetchall()
    tables=defaultdict(list)
    for schema,name,*col in rows:tables[schema,name].append(col)
    legacy=[f'{s}.{n}.{k}' for s,n,k,t,*_ in rows if t in ('json','jsonb')]
    out=['# 本地 PostgreSQL 数据字典','',f'共 {len(tables)} 张物理表、{len(rows)} 个字段。字段按库内顺序排列。约束及索引来自 PostgreSQL 系统目录。','',
         '## 待迁移的 JSONB 列','',f'本清单只统计物理存储，共 {len(legacy)} 列。兼容视图在查询时生成的接口对象不计入。','',
         *['- '+v for v in legacy],'','## 表和字段','']
    er=['# 数据关系','', '图中箭头从引用表指向被引用表，关系依据实际外键生成。','','```mermaid','flowchart LR']
    for (schema,name),cols in tables.items():
        table=schema+'.'+name
        out+=['### '+table,'',purpose(schema,name),'','|字段|类型|非空|默认值|说明|','|---|---|---|---|---|']
        for key,typ,required,default in cols:
            out.append('|'+ '|'.join([key,typ,'是' if required else '否',default,labels.get(key,key.replace('_',' '))])+'|')
        out.append('')
        for desc,target in db.execute("""SELECT pg_get_constraintdef(oid),confrelid::regclass::text FROM pg_constraint
          WHERE conrelid=%s::regclass AND contype IN ('p','u','c','f','x') ORDER BY conname""",(table,)):
            out.append('- `'+desc+'`')
            if target!='-':er.append('  '+table.replace('.','_')+' --> '+target.replace('.','_'))
        for index, in db.execute("""SELECT indexdef FROM pg_indexes WHERE schemaname=%s AND tablename=%s ORDER BY indexname""",(schema,name)):
            out.append('- `'+index+'`')
        out.append('')
    er+=['```','']
    for path,data in [('DATA_DICTIONARY.md',out),('RELATIONSHIPS.md',er)]:
        (root/'database'/path).write_text('\n'.join(data).rstrip()+'\n')
    print(out[2],out[6])
