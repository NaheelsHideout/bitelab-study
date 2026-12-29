export const FREQUENCIES = ["Never", "Less than monthly", "1–3 times per month", "At least weekly"] as const;
export const ANSWERS = ["Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree", "N/A"] as const;
export const QUESTIONS = [
  "The checkout was easy to use.",
  "It was clear what to do next at each checkout stage.",
  "The checkout information was easy to understand.",
  "The checkout required little effort.",
  "I could complete checkout quickly.",
  "The number of steps required felt reasonable.",
  "The interface helped me avoid selecting incorrect order details.",
  "I felt confident that the final order matched the task instructions.",
  "The amount of guidance was appropriate for my experience level.",
  "The shortcuts provided were useful for completing checkout.",
  "The placement of checkout controls was predictable.",
  "Overall, I was satisfied with this checkout experience."
];
export const TASKS = [
  { name:"Home delivery", address:"Home", slot:"12:30–13:00", handoff:"Leave at door", payment:"Demo card" },
  { name:"Office delivery", address:"Office", slot:"18:00–18:30", handoff:"Meet at door", payment:"Cash on delivery" }
] as const;
export type FormFields={address:string;slot:string;handoff:string;payment:string};
export type Version="A"|"B";
export type Trial={version:Version;task:number;elapsedMs:number;interactions:number;validationErrors:number;hiddenMs:number;restarts:number;fields:FormFields;incorrectFields?:number;errors?:number;success?:boolean};
export type Questionnaire={ratings:Record<string,Record<Version,string>>;preference:string;comment:string};
export type ResultRow={seq:number;code:string;frequency:string;created_at:string;completed_at:string;device:string;trials:Trial[];questionnaire:Questionnaire};
export function orderFor(seq:number):Version[]{return seq%2===1?["A","B"]:["B","A"]}
export function scoreTrial<T extends Trial>(t:T){
  const expected=TASKS[t.task];
  const incorrectFields=(["address","slot","handoff","payment"] as const).filter(k=>t.fields[k]!==expected[k]).length;
  return {...t,incorrectFields,errors:t.validationErrors+incorrectFields,success:incorrectFields===0};
}
