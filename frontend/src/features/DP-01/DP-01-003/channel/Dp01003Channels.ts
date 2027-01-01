export type ChannelProof={transaction_line:string;transaction_type:string;ticket_id:string;store_id:string;channel_id:string;
 source_id:string;upstream:string;basis:string;original_version?:string;original_line?:string;original_source?:string;
 matches?:string[][];source_hash:string}
export const channelDemo:Record<string,string>={source_ref:'S01',business_date:'2027-04-01',transaction_line:'DEMO1',channel_key:'DEMO2',day_key:'DEMO3',
 store_id:'S01',transaction_type:'线上',channel_id:'EC',original_version:'',original_line:'',ticket_id:''}
