const en5=[
'Voice samples | €17 to €24 per hour. | The rate will be set at the interview.',
'Bookkeeping | We pay €23 for each hour worked.',
'Reading test | One payment of €19 for the entire recording.',
'Travel photography | We will raffle a €75 voucher among all entries.',
'Data entry | €20 per hour, billed by the minute.',
'Logo design | Only the winner receives the €750 prize.',
'Discussion group | Flat fee of €52 for both sessions combined.',
'Tutoring | Each 60-minute lesson pays €28.',
'Focus group | €90 for one or both sessions? | Allocation is still open.',
'Survey | Your only compensation is entry into a €50 prize draw.',
'Music competition | Only the best remix wins €300.',
'Product diary | You receive a €65 voucher for the entire week.',
'Video call | Fee by agreement. | Duration 45 minutes.',
'Proofreading | Hourly pay of €19.50. | Two evenings a week.',
'Online interview | One payment of €37 for the completed interview.',
'App ideas | Only first place receives the €400 prize.',
'Scheduling | We pay €22 per hour worked, including training.',
'Chat evaluation | €13 to €20 per hour depending on qualifications.',
'Chess tournament | The winner receives €125. | Everyone else gets nothing.',
'Reading group | We pay a flat €48 for all four chapters combined.'];
for(let r of archive.data){
if(+r.id.slice(3)%2) continue;
r.original=r.text;r.originalSeen=r.seen;
r.text=en5[+r.id.slice(3)/2-1];
r.seen=r.text.split(' | ').slice(1,1+r.originalSeen.split(' | ').length).join(' | ');
}
const en8={
11:['€26 per hour between 8 and 10 am.','Between €26 and €39 per hour.'],
12:['We pay €44 per hour for 2–3 meetings.','Meetings pay €44–56 per hour.'],
13:['From June, the hourly rate is exactly €24.','The hourly rate is about €24.'],
14:['€52 per hour plus €16 for materials.','€52 to €68 per hour based on experience.'],
17:['One €72 fee for the report.','Up to €72 for the report.'],
18:['Exactly €110 for both interviews combined.','€110 to €140 for both interviews combined.'],
20:['Fixed fee of €90 for a video lasting 2 to 4 minutes.','The fixed price is still open. €90 is planned for the video.']};
for(let r of archive.rows)if(r.lang==='de'){r.source=r.text;r.text=en8[+r.id.slice(1,3)][r.id.endsWith('-e')?0:1]}
