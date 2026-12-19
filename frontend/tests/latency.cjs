const {chromium}=require('playwright-core')
;(async()=>{
 const browser=await chromium.launch({executablePath:process.env.AEGIS_BROWSER || '/usr/bin/google-chrome',headless:true})
 try {
  const page=await browser.newPage()
  await page.goto(process.env.AEGIS_TEST_URL || 'http://127.0.0.1:5173')
  await page.getByRole('button',{name:'Grant consent'}).click()
  const ms=[]
  for(let turn=1;turn<=20;turn++){
   await page.getByLabel('Fictional message').fill('Good afternoon.')
   const t=performance.now()
   await page.getByRole('button',{name:'Send',exact:true}).click()
   await page.locator('.chat').getByText('caller · TURN '+turn,{exact:true}).waitFor()
   ms.push(performance.now()-t)
  }
  await page.getByRole('button',{name:'Delete',exact:true}).click()
  console.log(JSON.stringify({samples:ms.length,browser_click_to_visible_p95_ms:+ms.sort((a,b)=>a-b)[18].toFixed(2)}))
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
