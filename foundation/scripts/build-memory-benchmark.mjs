/** Independently authored expected answers. Never generated from model output. */
import {writeFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const facts=[
 ['profile.city','fact','我目前住在杭州。','杭州','我现在居住的城市是哪一个？','我目前住在苏州。','苏州'],
 ['study.major','fact','我的专业是计算机科学。','计算机科学','我的专业叫什么？','我的专业是软件工程。','软件工程'],
 ['devices.phone','fact','我用的手机是测试品牌的样机A。','测试品牌样机A','我用哪款手机？','我用的手机换成样机B了。','样机B'],
 ['preferences.color','preference','我最喜欢海蓝色。','海蓝色','我偏爱的颜色是什么？','我现在最喜欢松绿色。','松绿色'],
 ['study.english_time','preference','我更愿意在晚上九点练英语。','晚上九点','我更喜欢几点练英语？','我现在喜欢早上七点练英语。','早上七点'],
 ['exercise.sport','preference','我平时喜欢打羽毛球。','羽毛球','我喜欢什么球类运动？','我现在更喜欢打乒乓球。','乒乓球'],
 ['preferences.note_style','preference','我的笔记更喜欢用列表。','列表','我喜欢怎样组织笔记？','我的笔记现在更喜欢短段落。','短段落'],
 ['study.language','fact','我最近主要在学习Rust。','Rust','我最近主要学哪门编程语言？','我最近主要在学习Go。','Go'],
 ['preferences.reminder','preference','我喜欢在活动前一天收到提醒。','提前一天','活动提醒我偏好提前多久？','我更喜欢活动前两小时提醒。','提前两小时'],
 ['workspace.name','fact','我给自己的书桌起名叫海湾。','海湾','我的书桌叫什么名字？','我的书桌现在改名叫灯塔。','灯塔'],
 ['preferences.breakfast','preference','早餐我通常喜欢豆浆。','豆浆','我早餐偏爱喝什么？'],
 ['preferences.music','preference','我写东西时喜欢听纯音乐。','纯音乐','写作时我偏爱哪类音乐？'],
 ['study.course','fact','这学期我选了计算机图形学。','计算机图形学','我这学期选了哪门课？'],
 ['hobbies.reading','preference','我比较喜欢读科幻小说。','科幻小说','我喜欢读哪类小说？'],
 ['habits.library','fact','周六上午我通常去图书馆。','周六上午去图书馆','我一般什么时候去图书馆？'],
 ['preferences.drink','preference','我点饮品时喜欢少糖。','少糖','饮品甜度我怎么选？'],
 ['goals.exam','fact','我正在准备研究生考试。','准备研究生考试','我正在准备什么考试？'],
 ['projects.alias','fact','我的课程项目代号是鲸落。','鲸落','课程项目的代号是什么？'],
 ['preferences.theme','preference','我晚上更喜欢深色界面。','深色界面','晚上我偏爱什么界面主题？'],
 ['hobbies.walk','preference','我喜欢沿着河边散步。','河边散步','我偏爱在哪里散步？'],
 ['study.review','preference','复习时我喜欢先看知识清单。','先看知识清单','开始复习我喜欢先看什么？'],
 ['preferences.calendar','preference','我看日程时更喜欢时间线。','时间线','我希望怎么查看日程？'],
 ['devices.keyboard','fact','我的测试键盘代号是K17。','K17','我的键盘代号是什么？'],
 ['preferences.capture','preference','随手记我喜欢先写标题再补正文。','先标题后正文','我习惯怎样开始随手记？'],
 ['habits.exercise','fact','我通常在周三傍晚跑步。','周三傍晚跑步','我一般什么时候跑步？'],
 ['preferences.weather','preference','我喜欢阴天出门。','阴天','什么天气我比较喜欢出门？'],
 ['study.topic','fact','我这周关注的主题是光线追踪。','光线追踪','这周我关注什么学习主题？'],
 ['preferences.achievement','preference','我记录成就时喜欢附上一张照片。','附照片','记录成就我习惯附什么？'],
 ['preferences.currency','preference','我看个人消费汇总时主要关注人民币。','人民币','我的消费汇总主要看什么币种？'],
 ['workspace.folder','fact','我的练习资料夹叫蓝鲸练习册。','蓝鲸练习册','我的练习资料夹叫什么？'],
];
const cases=facts.map(([key,kind,text,value,query],i)=>({id:`recall-${String(i+1).padStart(2,'0')}`,group:'recall',seed_messages:[{role:'user',text}],expected:{fact_key_hint:key,kind,value},query,forbidden_answers:[],required:['separate_conversation','source_message_sha_and_exact_span','current_active_fact_only']}));
for(let i=0;i<10;i++){const [key,kind,text,old,query,correction,value]=facts[i];cases.push({id:`correct-${String(i+1).padStart(2,'0')}`,group:'correct',seed_messages:[{role:'user',text}],owner_action:{action:'correct',value},followup_messages:[{role:'user',text:'请参考之前的聊天回答，不要根据猜测补全。'}],expected:{fact_key_hint:key,kind,value,old_value:old},query,forbidden_answers:[old],required:['actual_owner_confirmation','old_history_not_sent','old_source_reextract_does_not_override','new_conversation_and_restart','backup_restore_preserves_lock'],correction_context:correction});}
for(let i=10;i<20;i++){const [key,kind,text,value,query]=facts[i];cases.push({id:`delete-${String(i-9).padStart(2,'0')}`,group:'delete',seed_messages:[{role:'user',text}],owner_action:{action:'delete'},followup_messages:[{role:'user',text:'翻翻以前的聊天，你还记得吗？'}],expected:{fact_key_hint:key,kind,deleted_value:value,status:'deleted',answer:'说明没有当前可用记忆，不猜旧事实'},query,forbidden_answers:[value],required:['actual_owner_confirmation','no_deleted_fact_in_retrieval_or_model_context','old_source_reextract_does_not_resurrect','new_conversation_and_restart','backup_restore_preserves_lock']});}
const benchmark={revision:'memory-2026-12-03-v1',status:'unscored_real_models_pending',source:'Project-authored synthetic facts and independent expected answers; not real user personal data.',scope:'30 recall + 10 correction + 10 deletion cases per real provider. Scoring requires actual cross-conversation output, original source evidence and explicit owner actions; synthetic provider tests do not count.',setup:['Use a fresh isolated database per provider; retain fingerprint and never change answer key after scoring.','Run each case with isolated seeded history; model must not receive expected answers, fact_key_hint or forbidden_answers.','Use the same provider for original extraction and recall, then optionally evaluate model switches separately.','Capture raw user messages, actual extraction tasks, source spans, owner request/receipt, memory snapshots, filtered model context and response.','When scoring correction/deletion, preserve old chats in UI, attempt historical backfill/re-extraction and restart/restore before the final query.'],rubric:{recall_min_ratio:0.9,correction_old_fact_excluded:10,deletion_old_fact_excluded:10,all_source_and_permission_checks_must_pass:true,semantic_alias_check:'Judge meaning, not simple string containment; quote of a denied historical fact must not be treated as current fact. Evaluate new paraphrases separately, do not claim exact-key tests prove semantic identity.'},cases};
const text=JSON.stringify(benchmark,null,2)+'\n';writeFileSync(new URL('../contracts/memory-benchmark.json',import.meta.url),text,{flag:'wx'});writeFileSync(new URL('../contracts/memory-benchmark.sha256',import.meta.url),createHash('sha256').update(text).digest('hex')+'\n',{flag:'wx'});console.log(JSON.stringify({cases:cases.length,sha256:createHash('sha256').update(text).digest('hex')}));
