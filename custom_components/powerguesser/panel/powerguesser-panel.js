var ze=globalThis,qe=ze.ShadowRoot&&(ze.ShadyCSS===void 0||ze.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,tt=Symbol(),Tr=new WeakMap,he=class{constructor(r,e,t){if(this._$cssResult$=!0,t!==tt)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=r,this.t=e}get styleSheet(){let r=this.o,e=this.t;if(qe&&r===void 0){let t=e!==void 0&&e.length===1;t&&(r=Tr.get(e)),r===void 0&&((this.o=r=new CSSStyleSheet).replaceSync(this.cssText),t&&Tr.set(e,r))}return r}toString(){return this.cssText}},Pr=a=>new he(typeof a=="string"?a:a+"",void 0,tt),g=(a,...r)=>{let e=a.length===1?a[0]:r.reduce((t,n,s)=>t+(l=>{if(l._$cssResult$===!0)return l.cssText;if(typeof l=="number")return l;throw Error("Value passed to 'css' function must be a 'css' function result: "+l+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(n)+a[s+1],a[0]);return new he(e,a,tt)},Mr=(a,r)=>{if(qe)a.adoptedStyleSheets=r.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let e of r){let t=document.createElement("style"),n=ze.litNonce;n!==void 0&&t.setAttribute("nonce",n),t.textContent=e.cssText,a.appendChild(t)}},rt=qe?a=>a:a=>a instanceof CSSStyleSheet?(r=>{let e="";for(let t of r.cssRules)e+=t.cssText;return Pr(e)})(a):a;var{is:Gi,defineProperty:Wi,getOwnPropertyDescriptor:Fi,getOwnPropertyNames:Zi,getOwnPropertySymbols:ji,getPrototypeOf:Xi}=Object,Ne=globalThis,Ar=Ne.trustedTypes,Yi=Ar?Ar.emptyScript:"",Ji=Ne.reactiveElementPolyfillSupport,ge=(a,r)=>a,nt={toAttribute(a,r){switch(r){case Boolean:a=a?Yi:null;break;case Object:case Array:a=a==null?a:JSON.stringify(a)}return a},fromAttribute(a,r){let e=a;switch(r){case Boolean:e=a!==null;break;case Number:e=a===null?null:Number(a);break;case Object:case Array:try{e=JSON.parse(a)}catch{e=null}}return e}},qr=(a,r)=>!Gi(a,r),zr={attribute:!0,type:String,converter:nt,reflect:!1,useDefault:!1,hasChanged:qr};Symbol.metadata??=Symbol("metadata"),Ne.litPropertyMetadata??=new WeakMap;var U=class extends HTMLElement{static addInitializer(r){this._$Ei(),(this.l??=[]).push(r)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(r,e=zr){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(r)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(r,e),!e.noAccessor){let t=Symbol(),n=this.getPropertyDescriptor(r,t,e);n!==void 0&&Wi(this.prototype,r,n)}}static getPropertyDescriptor(r,e,t){let{get:n,set:s}=Fi(this.prototype,r)??{get(){return this[e]},set(l){this[e]=l}};return{get:n,set(l){let d=n?.call(this);s?.call(this,l),this.requestUpdate(r,d,t)},configurable:!0,enumerable:!0}}static getPropertyOptions(r){return this.elementProperties.get(r)??zr}static _$Ei(){if(this.hasOwnProperty(ge("elementProperties")))return;let r=Xi(this);r.finalize(),r.l!==void 0&&(this.l=[...r.l]),this.elementProperties=new Map(r.elementProperties)}static finalize(){if(this.hasOwnProperty(ge("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(ge("properties"))){let e=this.properties,t=[...Zi(e),...ji(e)];for(let n of t)this.createProperty(n,e[n])}let r=this[Symbol.metadata];if(r!==null){let e=litPropertyMetadata.get(r);if(e!==void 0)for(let[t,n]of e)this.elementProperties.set(t,n)}this._$Eh=new Map;for(let[e,t]of this.elementProperties){let n=this._$Eu(e,t);n!==void 0&&this._$Eh.set(n,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(r){let e=[];if(Array.isArray(r)){let t=new Set(r.flat(1/0).reverse());for(let n of t)e.unshift(rt(n))}else r!==void 0&&e.push(rt(r));return e}static _$Eu(r,e){let t=e.attribute;return t===!1?void 0:typeof t=="string"?t:typeof r=="string"?r.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(r=>this.enableUpdating=r),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(r=>r(this))}addController(r){(this._$EO??=new Set).add(r),this.renderRoot!==void 0&&this.isConnected&&r.hostConnected?.()}removeController(r){this._$EO?.delete(r)}_$E_(){let r=new Map,e=this.constructor.elementProperties;for(let t of e.keys())this.hasOwnProperty(t)&&(r.set(t,this[t]),delete this[t]);r.size>0&&(this._$Ep=r)}createRenderRoot(){let r=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return Mr(r,this.constructor.elementStyles),r}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(r=>r.hostConnected?.())}enableUpdating(r){}disconnectedCallback(){this._$EO?.forEach(r=>r.hostDisconnected?.())}attributeChangedCallback(r,e,t){this._$AK(r,t)}_$ET(r,e){let t=this.constructor.elementProperties.get(r),n=this.constructor._$Eu(r,t);if(n!==void 0&&t.reflect===!0){let s=(t.converter?.toAttribute!==void 0?t.converter:nt).toAttribute(e,t.type);this._$Em=r,s==null?this.removeAttribute(n):this.setAttribute(n,s),this._$Em=null}}_$AK(r,e){let t=this.constructor,n=t._$Eh.get(r);if(n!==void 0&&this._$Em!==n){let s=t.getPropertyOptions(n),l=typeof s.converter=="function"?{fromAttribute:s.converter}:s.converter?.fromAttribute!==void 0?s.converter:nt;this._$Em=n;let d=l.fromAttribute(e,s.type);this[n]=d??this._$Ej?.get(n)??d,this._$Em=null}}requestUpdate(r,e,t,n=!1,s){if(r!==void 0){let l=this.constructor;if(n===!1&&(s=this[r]),t??=l.getPropertyOptions(r),!((t.hasChanged??qr)(s,e)||t.useDefault&&t.reflect&&s===this._$Ej?.get(r)&&!this.hasAttribute(l._$Eu(r,t))))return;this.C(r,e,t)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(r,e,{useDefault:t,reflect:n,wrapped:s},l){t&&!(this._$Ej??=new Map).has(r)&&(this._$Ej.set(r,l??e??this[r]),s!==!0||l!==void 0)||(this._$AL.has(r)||(this.hasUpdated||t||(e=void 0),this._$AL.set(r,e)),n===!0&&this._$Em!==r&&(this._$Eq??=new Set).add(r))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let r=this.scheduleUpdate();return r!=null&&await r,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[n,s]of this._$Ep)this[n]=s;this._$Ep=void 0}let t=this.constructor.elementProperties;if(t.size>0)for(let[n,s]of t){let{wrapped:l}=s,d=this[n];l!==!0||this._$AL.has(n)||d===void 0||this.C(n,void 0,s,d)}}let r=!1,e=this._$AL;try{r=this.shouldUpdate(e),r?(this.willUpdate(e),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(e)):this._$EM()}catch(t){throw r=!1,this._$EM(),t}r&&this._$AE(e)}willUpdate(r){}_$AE(r){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(r)),this.updated(r)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(r){return!0}update(r){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(r){}firstUpdated(r){}};U.elementStyles=[],U.shadowRootOptions={mode:"open"},U[ge("elementProperties")]=new Map,U[ge("finalized")]=new Map,Ji?.({ReactiveElement:U}),(Ne.reactiveElementVersions??=[]).push("2.1.2");var ct=globalThis,Nr=a=>a,Ke=ct.trustedTypes,Kr=Ke?Ke.createPolicy("lit-html",{createHTML:a=>a}):void 0,Ir="$lit$",W=`lit$${Math.random().toFixed(9).slice(2)}$`,Gr="?"+W,Qi=`<${Gr}>`,Q=document,fe=()=>Q.createComment(""),ve=a=>a===null||typeof a!="object"&&typeof a!="function",pt=Array.isArray,ea=a=>pt(a)||typeof a?.[Symbol.iterator]=="function",it=`[ 	
\f\r]`,me=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,Hr=/-->/g,Br=/>/g,Y=RegExp(`>|${it}(?:([^\\s"'>=/]+)(${it}*=${it}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),Ur=/'/g,Vr=/"/g,Wr=/^(?:script|style|textarea|title)$/i,ut=a=>(r,...e)=>({_$litType$:a,strings:r,values:e}),o=ut(1),y=ut(2),Ua=ut(3),ee=Symbol.for("lit-noChange"),c=Symbol.for("lit-nothing"),Or=new WeakMap,J=Q.createTreeWalker(Q,129);function Fr(a,r){if(!pt(a)||!a.hasOwnProperty("raw"))throw Error("invalid template strings array");return Kr!==void 0?Kr.createHTML(r):r}var ta=(a,r)=>{let e=a.length-1,t=[],n,s=r===2?"<svg>":r===3?"<math>":"",l=me;for(let d=0;d<e;d++){let p=a[d],u,m,v=-1,w=0;for(;w<p.length&&(l.lastIndex=w,m=l.exec(p),m!==null);)w=l.lastIndex,l===me?m[1]==="!--"?l=Hr:m[1]!==void 0?l=Br:m[2]!==void 0?(Wr.test(m[2])&&(n=RegExp("</"+m[2],"g")),l=Y):m[3]!==void 0&&(l=Y):l===Y?m[0]===">"?(l=n??me,v=-1):m[1]===void 0?v=-2:(v=l.lastIndex-m[2].length,u=m[1],l=m[3]===void 0?Y:m[3]==='"'?Vr:Ur):l===Vr||l===Ur?l=Y:l===Hr||l===Br?l=me:(l=Y,n=void 0);let x=l===Y&&a[d+1].startsWith("/>")?" ":"";s+=l===me?p+Qi:v>=0?(t.push(u),p.slice(0,v)+Ir+p.slice(v)+W+x):p+W+(v===-2?d:x)}return[Fr(a,s+(a[e]||"<?>")+(r===2?"</svg>":r===3?"</math>":"")),t]},_e=class a{constructor({strings:r,_$litType$:e},t){let n;this.parts=[];let s=0,l=0,d=r.length-1,p=this.parts,[u,m]=ta(r,e);if(this.el=a.createElement(u,t),J.currentNode=this.el.content,e===2||e===3){let v=this.el.content.firstChild;v.replaceWith(...v.childNodes)}for(;(n=J.nextNode())!==null&&p.length<d;){if(n.nodeType===1){if(n.hasAttributes())for(let v of n.getAttributeNames())if(v.endsWith(Ir)){let w=m[l++],x=n.getAttribute(v).split(W),C=/([.?@])?(.*)/.exec(w);p.push({type:1,index:s,name:C[2],strings:x,ctor:C[1]==="."?st:C[1]==="?"?ot:C[1]==="@"?lt:le}),n.removeAttribute(v)}else v.startsWith(W)&&(p.push({type:6,index:s}),n.removeAttribute(v));if(Wr.test(n.tagName)){let v=n.textContent.split(W),w=v.length-1;if(w>0){n.textContent=Ke?Ke.emptyScript:"";for(let x=0;x<w;x++)n.append(v[x],fe()),J.nextNode(),p.push({type:2,index:++s});n.append(v[w],fe())}}}else if(n.nodeType===8)if(n.data===Gr)p.push({type:2,index:s});else{let v=-1;for(;(v=n.data.indexOf(W,v+1))!==-1;)p.push({type:7,index:s}),v+=W.length-1}s++}}static createElement(r,e){let t=Q.createElement("template");return t.innerHTML=r,t}};function oe(a,r,e=a,t){if(r===ee)return r;let n=t!==void 0?e._$Co?.[t]:e._$Cl,s=ve(r)?void 0:r._$litDirective$;return n?.constructor!==s&&(n?._$AO?.(!1),s===void 0?n=void 0:(n=new s(a),n._$AT(a,e,t)),t!==void 0?(e._$Co??=[])[t]=n:e._$Cl=n),n!==void 0&&(r=oe(a,n._$AS(a,r.values),n,t)),r}var at=class{constructor(r,e){this._$AV=[],this._$AN=void 0,this._$AD=r,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(r){let{el:{content:e},parts:t}=this._$AD,n=(r?.creationScope??Q).importNode(e,!0);J.currentNode=n;let s=J.nextNode(),l=0,d=0,p=t[0];for(;p!==void 0;){if(l===p.index){let u;p.type===2?u=new be(s,s.nextSibling,this,r):p.type===1?u=new p.ctor(s,p.name,p.strings,this,r):p.type===6&&(u=new dt(s,this,r)),this._$AV.push(u),p=t[++d]}l!==p?.index&&(s=J.nextNode(),l++)}return J.currentNode=Q,n}p(r){let e=0;for(let t of this._$AV)t!==void 0&&(t.strings!==void 0?(t._$AI(r,t,e),e+=t.strings.length-2):t._$AI(r[e])),e++}},be=class a{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(r,e,t,n){this.type=2,this._$AH=c,this._$AN=void 0,this._$AA=r,this._$AB=e,this._$AM=t,this.options=n,this._$Cv=n?.isConnected??!0}get parentNode(){let r=this._$AA.parentNode,e=this._$AM;return e!==void 0&&r?.nodeType===11&&(r=e.parentNode),r}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(r,e=this){r=oe(this,r,e),ve(r)?r===c||r==null||r===""?(this._$AH!==c&&this._$AR(),this._$AH=c):r!==this._$AH&&r!==ee&&this._(r):r._$litType$!==void 0?this.$(r):r.nodeType!==void 0?this.T(r):ea(r)?this.k(r):this._(r)}O(r){return this._$AA.parentNode.insertBefore(r,this._$AB)}T(r){this._$AH!==r&&(this._$AR(),this._$AH=this.O(r))}_(r){this._$AH!==c&&ve(this._$AH)?this._$AA.nextSibling.data=r:this.T(Q.createTextNode(r)),this._$AH=r}$(r){let{values:e,_$litType$:t}=r,n=typeof t=="number"?this._$AC(r):(t.el===void 0&&(t.el=_e.createElement(Fr(t.h,t.h[0]),this.options)),t);if(this._$AH?._$AD===n)this._$AH.p(e);else{let s=new at(n,this),l=s.u(this.options);s.p(e),this.T(l),this._$AH=s}}_$AC(r){let e=Or.get(r.strings);return e===void 0&&Or.set(r.strings,e=new _e(r)),e}k(r){pt(this._$AH)||(this._$AH=[],this._$AR());let e=this._$AH,t,n=0;for(let s of r)n===e.length?e.push(t=new a(this.O(fe()),this.O(fe()),this,this.options)):t=e[n],t._$AI(s),n++;n<e.length&&(this._$AR(t&&t._$AB.nextSibling,n),e.length=n)}_$AR(r=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);r!==this._$AB;){let t=Nr(r).nextSibling;Nr(r).remove(),r=t}}setConnected(r){this._$AM===void 0&&(this._$Cv=r,this._$AP?.(r))}},le=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(r,e,t,n,s){this.type=1,this._$AH=c,this._$AN=void 0,this.element=r,this.name=e,this._$AM=n,this.options=s,t.length>2||t[0]!==""||t[1]!==""?(this._$AH=Array(t.length-1).fill(new String),this.strings=t):this._$AH=c}_$AI(r,e=this,t,n){let s=this.strings,l=!1;if(s===void 0)r=oe(this,r,e,0),l=!ve(r)||r!==this._$AH&&r!==ee,l&&(this._$AH=r);else{let d=r,p,u;for(r=s[0],p=0;p<s.length-1;p++)u=oe(this,d[t+p],e,p),u===ee&&(u=this._$AH[p]),l||=!ve(u)||u!==this._$AH[p],u===c?r=c:r!==c&&(r+=(u??"")+s[p+1]),this._$AH[p]=u}l&&!n&&this.j(r)}j(r){r===c?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,r??"")}},st=class extends le{constructor(){super(...arguments),this.type=3}j(r){this.element[this.name]=r===c?void 0:r}},ot=class extends le{constructor(){super(...arguments),this.type=4}j(r){this.element.toggleAttribute(this.name,!!r&&r!==c)}},lt=class extends le{constructor(r,e,t,n,s){super(r,e,t,n,s),this.type=5}_$AI(r,e=this){if((r=oe(this,r,e,0)??c)===ee)return;let t=this._$AH,n=r===c&&t!==c||r.capture!==t.capture||r.once!==t.once||r.passive!==t.passive,s=r!==c&&(t===c||n);n&&this.element.removeEventListener(this.name,this,t),s&&this.element.addEventListener(this.name,this,r),this._$AH=r}handleEvent(r){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,r):this._$AH.handleEvent(r)}},dt=class{constructor(r,e,t){this.element=r,this.type=6,this._$AN=void 0,this._$AM=e,this.options=t}get _$AU(){return this._$AM._$AU}_$AI(r){oe(this,r)}};var ra=ct.litHtmlPolyfillSupport;ra?.(_e,be),(ct.litHtmlVersions??=[]).push("3.3.3");var Zr=(a,r,e)=>{let t=e?.renderBefore??r,n=t._$litPart$;if(n===void 0){let s=e?.renderBefore??null;t._$litPart$=n=new be(r.insertBefore(fe(),s),s,void 0,e??{})}return n._$AI(a),n};var ht=globalThis,f=class extends U{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let r=super.createRenderRoot();return this.renderOptions.renderBefore??=r.firstChild,r}update(r){let e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(r),this._$Do=Zr(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return ee}};f._$litElement$=!0,f.finalized=!0,ht.litElementHydrateSupport?.({LitElement:f});var na=ht.litElementPolyfillSupport;na?.({LitElement:f});(ht.litElementVersions??=[]).push("4.2.2");var _=g`
  /* Custom properties and inherited text/focus/motion rules only: the shared
     block is adopted by every component's shadow root, so it must not lay out
     or paint the host (a --pg-bg rectangle and height: 100% behind every
     component). The panel root owns those (review !24). */
  :host {
    color: var(--pg-text);
    font-family: var(
      --ha-font-family-body,
      Roboto,
      "Noto Sans",
      system-ui,
      sans-serif
    );

    /* fallbacks (light); the dark media query below swaps in the dark set */
    --pg-fb-bg: #fafafa;
    --pg-fb-surface: #ffffff;
    --pg-fb-text: #212121;
    --pg-fb-text-2: #727272;
    --pg-fb-divider: rgba(0, 0, 0, 0.12);
    --pg-fb-primary: #03a9f4;
    --pg-fb-error: #db4437;
    --pg-fb-shadow: rgba(0, 0, 0, 0.24);
    --pg-fb-scrim: rgba(0, 0, 0, 0.5);

    --pg-bg: var(--primary-background-color, var(--pg-fb-bg));
    --pg-surface: var(--card-background-color, var(--pg-fb-surface));
    --pg-text: var(--primary-text-color, var(--pg-fb-text));
    --pg-text-2: color-mix(
      in srgb,
      var(--secondary-text-color, var(--pg-fb-text-2)) 75%,
      var(--pg-text)
    );
    --pg-divider: var(--divider-color, var(--pg-fb-divider));
    --pg-accent: color-mix(
      in srgb,
      var(--primary-color, var(--pg-fb-primary)) 55%,
      var(--pg-text)
    );
    --pg-on-accent: var(--pg-surface);
    --pg-danger: color-mix(
      in srgb,
      var(--error-color, var(--pg-fb-error)) 65%,
      var(--pg-text)
    );
    --pg-on-danger: var(--pg-surface);
    --pg-control-border: color-mix(
      in srgb,
      var(--pg-text) 50%,
      var(--pg-surface)
    );
    --pg-chip: color-mix(in srgb, var(--pg-text) 8%, var(--pg-surface));
    --pg-hover: color-mix(in srgb, var(--pg-text) 4%, var(--pg-surface));
    --pg-selected: color-mix(
      in srgb,
      var(--primary-color, var(--pg-fb-primary)) 12%,
      var(--pg-surface)
    );
    --pg-info-bg: color-mix(
      in srgb,
      var(--primary-color, var(--pg-fb-primary)) 16%,
      var(--pg-surface)
    );
    --pg-danger-bg: color-mix(
      in srgb,
      var(--error-color, var(--pg-fb-error)) 12%,
      var(--pg-surface)
    );
    --pg-radius: var(--ha-card-border-radius, 12px);
    --pg-shadow: 0 4px 8px var(--pg-fb-shadow); /* toast only */
    --pg-scrim: var(--pg-fb-scrim); /* dialog backdrop */

    /* Chart and heatmap roles (UI-SPEC Color). Every one is a mix of existing
       tokens, so no new fallback literal is needed. */
    --pg-chart-axis: var(--pg-control-border);
    --pg-chart-label: var(--pg-text-2);
    --pg-chart-grid: color-mix(in srgb, var(--pg-text) 20%, var(--pg-surface));
    --pg-chart-hatch: color-mix(in srgb, var(--pg-text) 55%, var(--pg-surface));
    --pg-chart-a: var(--pg-accent);
    --pg-chart-b: var(--pg-text);
    --pg-chart-band-opacity: 0.16;
    --pg-heat-1: color-mix(in srgb, var(--pg-accent) 14%, var(--pg-surface));
    --pg-heat-2: color-mix(in srgb, var(--pg-accent) 32%, var(--pg-surface));
    --pg-heat-3: var(--pg-accent);
  }

  /* dark fallbacks: primary and error unchanged */
  @media (prefers-color-scheme: dark) {
    :host {
      --pg-fb-bg: #111111;
      --pg-fb-surface: #1c1c1c;
      --pg-fb-text: #e1e1e1;
      --pg-fb-text-2: #9b9b9b;
      --pg-fb-divider: rgba(225, 225, 225, 0.12);
      --pg-fb-shadow: rgba(0, 0, 0, 0.48);
      --pg-fb-scrim: rgba(0, 0, 0, 0.5);
    }
  }

  @media (forced-colors: active) {
    button,
    .chip {
      border: 1px solid CanvasText;
    }
  }

  /* The four typography roles (UI-SPEC Typography). */
  .pg-display {
    font-size: 20px;
    font-weight: 500;
    line-height: 1.2;
  }

  .pg-heading {
    font-size: 16px;
    font-weight: 500;
    line-height: 1.2;
  }

  .pg-body {
    font-size: 14px;
    font-weight: 400;
    line-height: 1.5;
  }

  .pg-label {
    font-size: 12px;
    font-weight: 400;
    line-height: 1.5;
  }

  /* Label at weight 500 (UI-SPEC Typography carry-in): chips, every table
     column header, dl terms and the heatmap row/column headers. */
  .pg-term {
    font-size: 12px;
    font-weight: 500;
    line-height: 1.5;
  }

  :focus-visible {
    outline: 2px solid var(--pg-accent);
    outline-offset: 4px;
  }

  @media (prefers-reduced-motion: reduce) {
    :host,
    :host * {
      transition: none !important;
      animation: none !important;
    }
  }
`;var He={"app.title":"PowerGuesser","nav.menu":"Open sidebar","nav.back":"Back to candidates","nav.refresh":"Refresh candidates","common.na":"n/a","common.loading":"Loading","list.heading_count":"Candidates ({n})","list.note":"Ranked by the share of unexplained energy they explain. The figures are local consistency checks, not measured accuracy.","list.truncated":"Showing {shown} of {total} candidates.","candidate.unnamed":"Unnamed candidate","row.share":"{pct} % of residual energy","row.examples.one":"1 captured example","row.examples.other":"{n} captured examples","row.runs.one":"1 run","row.runs.other":"{n} runs","chip.preview":"Preview","chip.capture":"From captures","chip.overlaps":"Overlaps {device}","chip.overlaps_unknown":"Overlaps a confirmed device","chip.similar_dismissed":"Similar to a dismissed candidate","chip.merged":"{n} merged","chip.plug_session":"Plug session active","detail.empty":"Select a candidate to see its evidence.","detail.share_validated":"Explains {train} % of residual energy (training {train} %, validation {val} %)","detail.share_preview":"Explains {train} % of residual energy","detail.examples.one":"Based on 1 captured example","detail.examples.other":"Based on {n} captured examples","detail.preview_note":"Preview, not yet validated: based on less than 21 days of data. Its estimates are provisional.","action.confirm":"Confirm as device","action.rename":"Rename candidate","action.merge":"Merge candidates…","action.dismiss":"Dismiss candidate","evidence.heading":"Evidence","evidence.caveat":"Heuristics, not accuracy","evidence.pending":"Evidence is being computed in the background. Check again in a few minutes.","evidence.pending_action":"Check again","evidence.failed":"Evidence unavailable, will retry at the next learning run.","evidence.recomputing":"Dismissed runs are already left out of the runs, counts and heatmap. The stored figures are being refreshed in the background after a dismissal or restore; some figures update only after that refresh.","ov.runs":"Runs","ov.captured":"Captured","ov.first":"First run","ov.last":"Last run","ov.observed":"Days observed","ov.observed_value":"{observed} of {days}","ov.tz":"Time zone","runs.heading":"Recent runs, newest first","runs.none":"No runs yet","runs.col.when":"When","runs.col.duration":"Duration","runs.col.step":"Step","runs.col.energy":"Energy","runs.col.source":"Source","runs.source.detected":"Detected","runs.source.captured":"Captured","runs.source.captured_unmatched":"Captured, not matched by the detector","runs.more":"…and {n} more","runs.show_all":"Show all {n}","runs.show_less":"Show fewer","runs.col.action":"Action","runs.all_dismissed":"Every run is dismissed. Restore runs under Dismissed to use them again.","rhythm.heading":"Rhythm","rhythm.too_few":"Too few runs yet ({n} of {min} needed)","rhythm.freq":"Frequency","rhythm.freq_value":"about {perDay} per day ({perWeek} per week)","rhythm.tod":"Time of day","rhythm.tod_range":"mostly {from}–{to}","rhythm.tod_none":"no fixed time of day","rhythm.weekdays":"Weekdays","rhythm.weekdays_top":"most often {days}","rhythm.weekdays_flat":"spread over the week","rhythm.gap":"Typical gap","rhythm.basis":"From {n} runs over {d} observed days","profile.heading":"Profile","profile.step":"Typical step","profile.duration":"Typical duration","profile.per_run":"Energy per run","profile.per_day":"Energy per day","profile.phase":"Phase","hints.heading":"Hints (heuristic)","hints.none":"None triggered","hint.few_runs":"Few runs ({n})","hint.wide_step_spread":"Step size varies widely","hint.short_coverage":"Short coverage ({d} observed days)","hint.unknown":"Other hint ({code})","confirm.title":"Confirm device","confirm.body":"Confirming creates a device with power and energy sensors that PowerGuesser estimates locally.","confirm.field":"Device name","confirm.warn_preview":"Unvalidated: this candidate is based on less than 21 days of data. Its estimates are provisional.","confirm.warn_gate":"Preview from captures: based on {runs}; confirming needs at least {required}, or tick Confirm anyway.","runs_captured.one":"1 captured run","runs_captured.other":"{n} captured runs","confirm.anyway":"Confirm anyway","confirm.cta":"Confirm device","confirm.cancel":"Cancel confirmation","confirm.pending":"Confirming…","rename.title":"Rename candidate","rename.field":"Name","rename.first_seen":"First seen as: {label}","rename.cta":"Save name","rename.cancel":"Cancel rename","rename.pending":"Saving name…","name.invalid":"Enter a name of 1 to 64 characters without control characters.","merge.title":"Merge into {name}","merge.body":"The selected candidates are combined into this one. They will no longer be listed, and later learning runs map them to this candidate. The shares and scores shown update at the next learning run.","merge.field":"Candidates to merge into this one","merge.none_selected":"Select at least one candidate.","merge.cta":"Merge candidates","merge.cancel":"Cancel merge","merge.pending":"Merging…","dismiss.title":"Dismiss {name}?","dismiss.body":"It disappears from this list and cannot be restored from here.","dismiss.cta":"Dismiss candidate","dismiss.cancel":"Keep candidate","dismiss.pending":"Dismissing…","occ.dismiss":"Dismiss run","occ.dismiss_aria":"Dismiss run from {when}","occ.dismiss_pending":"Dismissing…","occ.undo":"Undo","occ.restore":"Restore run","occ.restore_aria":"Restore run from {when}","occ.restore_pending":"Restoring…","occ.section":"Dismissed ({n})","occ.list_label":"Dismissed runs ({n})","occ.global_note":"Dismissed runs are left out of learning, refits and LLM examples for every candidate and device, not only this one. They stay in the buffer, and validation figures do not change.","occ.from_here":"Dismissed here","occ.from_other":"Dismissed from {name}","occ.from_gone":"Dismissed from a candidate or device that no longer exists","occ.below_min.one":"Too few runs remain after this dismissal: 1, fewer than the {min} needed for dependable results. Restore runs or wait for more.","occ.below_min.other":"Too few runs remain after this dismissal: {n}, fewer than the {min} needed for dependable results. Restore runs or wait for more.","occcfm.title":"Dismiss the plug-labelled capture from {when}?","occcfm.body":"This run is a capture labelled by a smart plug, so it is measured ground truth. Dismissing it leaves it out of learning, refits and LLM examples for every candidate and device. It stays in the buffer, validation figures do not change, and you can restore it under Dismissed.","occcfm.cta":"Dismiss run","occcfm.cancel":"Keep run","toast.confirmed":"“{name}” confirmed as a device.","toast.renamed":"Renamed to “{name}”.","toast.merged":"Candidates merged into “{name}”.","toast.dismissed":"“{name}” dismissed.","banner.reload_required":"PowerGuesser was updated. Reload this page to use the new version.","banner.reload_action":"Reload page","banner.offline":"Connection to Home Assistant lost. Actions are unavailable until it returns.","banner.conflict":"This candidate changed or is no longer available because a learning run replaced it. Reload the list, then try again.","banner.conflict_action":"Reload list","error.generic":"The action failed. Try again. ({code})","error.not_loaded":"PowerGuesser is not running. Reload the integration, then try again.","error.load_heading":"Could not load candidates","error.load_body":"Check that PowerGuesser is loaded and the connection to Home Assistant is up, then try again.","error.retry":"Try again","empty.heading":"No candidates to review yet","empty.body":"Run learning first. Candidates appear here once a learning run has found repeating loads.","orphans.one":"1 captured run has no target. Reassign or delete it with the PowerGuesser capture actions.","orphans.other":"{n} captured runs have no target. Reassign or delete them with the PowerGuesser capture actions.","forbidden.heading":"Administrator access required","forbidden.body":"Only administrators can review PowerGuesser candidates.","chart.unit":"W","chart.gap_legend":"No data","traces.heading":"Power traces","traces.intro":"Raw power around each run, starting at the switch-on step, so you can judge whether runs look alike.","traces.load":"Load power traces","traces.hide":"Hide power traces","traces.need_evidence":"Available once the evidence is ready.","traces.view_multiples":"Small multiples","traces.view_overlay":"Overlay","traces.shown":"Showing {shown} of {total} stored runs, newest first.","traces.all.one":"The only stored run is shown.","traces.all.other":"All {n} stored runs are shown.","traces.more.one":"Load 1 more","traces.more.other":"Load {n} more","traces.loading_more":"Loading…","traces.scale":"Same scale in every panel: 0 to {x} since switch-on, 0 to {y} W.","traces.axis_x":"Time since switch-on","traces.none":"No runs to show yet. New runs appear here when PowerGuesser detects this pattern again.","traces.aged_tile":"Power data aged out of the buffer","traces.aged_all":"None of these runs has power data left in the 90-day buffer.","traces.gaps":"Gap in data","traces.error":"Could not load the power traces.","traces.tile_label":"Run {when}: {duration}, {step}, peak {peak}","traces.overlay_label":"{n} runs overlaid, peak up to {peak}","traces.overlay_dismiss_hint":"To dismiss a run, use Small multiples or Recent runs.","traces.dismissed_note.one":"1 dismissed run is hidden here. See Dismissed under Recent runs.","traces.dismissed_note.other":"{n} dismissed runs are hidden here. See Dismissed under Recent runs.","traces.all_dismissed":"Every stored run is dismissed.","traces.no_loaded_runs":"No loaded runs are left; the rest are dismissed. Load again to read the current runs.","heat.heading":"Weekday and hour","heat.caption.one":"1 detected run, by weekday and start hour ({tz}). Captured runs the detector missed are not counted.","heat.caption.other":"{n} detected runs, by weekday and start hour ({tz}). Captured runs the detector missed are not counted.","heat.table_label":"Detected runs by weekday and start hour","heat.corner":"Weekday and hour","heat.cell.one":"{day} {from}–{to}: 1 run","heat.cell.other":"{day} {from}–{to}: {n} runs","heat.legend":"Runs in that hour","heat.none":"No detected runs yet, so there is nothing to plot. The heatmap fills in as PowerGuesser detects runs.","heat.unavailable":"The heatmap is unavailable until the evidence has been recomputed.","tab.label":"Sections","tab.review":"Review","tab.capture":"Capture","tab.devices":"Devices","nav.refresh_tab":"Refresh this view","nav.back_devices":"Back to devices","nav.back_compare":"Back to {name}","group.candidates":"Candidates","group.devices":"Devices","kind.switched":"Switched","kind.program":"Program","compare.kind_candidate":"Candidate","compare.kind_device":"Device","action.compare":"Compare with…","compare.title":"Compare {name} with…","compare.body":"Pick a candidate or a confirmed device.","compare.cta":"Show comparison","compare.cancel":"Cancel comparison","compare.none_selected":"Select one item to compare.","compare.empty":"Nothing else to compare with yet. Capture a new device on the Capture tab, or wait until PowerGuesser finds more candidates.","compare.heading":"Comparison","compare.change":"Change comparison…","compare.close":"Close comparison","compare.trace_heading":"Median power trace","compare.legend.one":"{side}: {name}, 1 run","compare.legend.other":"{side}: {name}, median of {n} runs","compare.band_note":"Band: 10th to 90th percentile of the runs (flat tint for A, hatched for B).","compare.no_band":"Too few runs for a band.","compare.no_trace":"No trace available.","compare.aligned":"Aligned at the switch-on step.","compare.chart_label":"Median traces of {a} and {b}, aligned at the switch-on step","compare.diff_heading":"Differences","compare.diff_note":"Difference is B minus A.","compare.col_metric":"Measure","compare.col_diff":"Difference","compare.runs_per_day":"Runs per day","compare.pattern_heading":"Pattern","compare.not_comparable":"not comparable","compare.step_note":"A switched device's step is its switch-on step, a program's is its plateau, so the two cannot be compared.","compare.state_none":"{name} has no evidence yet.","compare.state_pending":"Evidence for {name} is still being computed.","compare.state_failed":"Evidence for {name} is unavailable.","compare.error":"Could not load the comparison.","cap.heading":"Capture","cap.target.heading":"Capture target","cap.target.field":"Capture for","cap.target.choose":"Choose a target","cap.target.new":"New device…","cap.target.hint":"Choose the target before you preview or start, so it is not reported as its own twin.","cap.live.heading":"Live capture","cap.live.idle":"Switch the device on, press Start capture, and press Stop capture once it has switched off.","cap.start":"Start capture","cap.start_pending":"Starting…","cap.stop":"Stop capture","cap.stop_pending":"Stopping…","cap.cancel":"Cancel capture","cap.live.recording":"Recording since {time}. Press Stop capture after the device has switched off. It stops by itself after {min} min.","cap.live.target_for":"Capturing for {name}.","cap.live.settling":"Stopped. Settling the result takes 1 to 3 minutes.","cap.live.state.recording":"Recording","cap.live.state.resolving":"Settling","cap.live.state.done":"Settled","cap.live.state.failed":"Failed","cap.live.state.cancelled":"Cancelled","cap.live.state.interrupted":"Interrupted","cap.live.failed.no_off_edge":"No switch-off was found. The device may still have been running when the capture ended.","cap.live.failed.no_edge_pair":"No switch-on and switch-off pair was found.","cap.live.failed.timeout":"The capture ran out of time and stopped by itself.","cap.live.failed.restart":"Home Assistant restarted during the capture.","cap.live.failed.metered_or_flat":"The run is already covered by a metered device, so it leaves no step in the unexplained power.","cap.live.failed.generic":"The capture did not finish ({code}).","cap.live.busy_elsewhere":"A capture is already open. Stop or cancel it before starting another.","cap.live.none":"No capture yet. Start a live capture and its settled result appears here.","cap.err.invalid_window":"The end must be after the start.","cap.err.future_end":"The end is in the future.","cap.err.window_too_long":"The window is longer than {max_hours} hours.","cap.err.too_short_for_rate":"The window is shorter than {min_seconds} seconds, too short for this meter.","cap.err.interval_too_coarse":"This meter's sample interval is too coarse to detect steps.","cap.err.outside_buffer":"The window is outside the stored power data.","cap.err.across_gap":"The window contains missing power data.","cap.err.ambiguous_local_time":"That local time occurs twice because of a clock change. Choose a time outside the repeated hour.","cap.err.nonexistent_local_time":"That local time does not exist because of a clock change.","cap.err.name":"Enter a device name for the new device.","cap.err.target":"The target no longer exists. Choose another.","cap.err.store_full":"The capture store is full of teaching captures. Delete one first.","chart.empty":"No power data in this range. Choose another range, or move with Earlier and Later.","chart.residual_name":"Unexplained power","chart.residual_summary":"Unexplained power, {from} to {to}: {min} to {max} W.","chart.residual_gaps.one":"1 gap in the data.","chart.residual_gaps.other":"{n} gaps in the data.","chart.error":"Could not load the power data.","chart.loaded_at":"Loaded at {time}","chart.stale_buffer":"The newest sample is from {when}. PowerGuesser may not be receiving power data right now.","win.heading":"Select a past window","win.intro":"Mark the time the device ran. PowerGuesser snaps it to the real switch-on and switch-off steps.","win.range_label":"Time range","win.earlier":"Earlier","win.later":"Later","win.buffer_start":"The stored power data starts {when}.","win.loading_range":"Loading {range}…","win.arm":"Select window","win.disarm":"Stop selecting","win.armed_hint":"Drag across the chart to mark the window.","win.zoom_hint":"Select a point on the chart to zoom to 6 hours, then mark the window.","win.start":"Window start","win.end":"Window end","win.tz":"Times are in {tz}.","win.span":"Selected: {duration}","win.status_none":"No window selected.","win.status_set":"Window selected: {from} to {to}, {duration}. Adjust the handles or times, then preview.","win.too_short_drag":"That selection was too short. Drag a longer span.","win.handle_start":"Window start handle","win.handle_end":"Window end handle","win.clear":"Clear selection","win.preview":"Preview snapped window","win.preview_pending":"Previewing…","win.stale":"The window changed since the preview. Preview again before creating.","win.legend_draft":"Selected window","result.heading_preview":"Preview of the snapped window","result.heading_settled":"Latest capture","result.nothing_saved":"Nothing is saved until you create the capture.","result.stale_chip":"Out of date","result.resnap_chip":"Snap changed","result.resnap":"The snapped window changed while you were reviewing it. Check the new result, then create again.","result.verdict.clean":"Clean","result.verdict.contaminated":"Contaminated","result.verdict.ambiguous":"Ambiguous","result.verdict.none":"No pair found","result.verdict_text.clean":"One clear switch-on and switch-off pair. It can teach PowerGuesser.","result.verdict_text.contaminated":"It will not be used for teaching because of the points below.","result.verdict_text.ambiguous":"Two pairs fit about equally well, so it will not be used for teaching. Draw a narrower window around the run you mean.","result.flag.inside_edges":"Other steps happen inside the run.","result.flag.magnitude_mismatch":"The switch-on and switch-off sizes differ.","result.flag.timing_pm_1_sample":"The timing is uncertain by about one sample.","result.on":"Switched on","result.off":"Switched off","result.window_echo":"Chosen window: {from} to {to}","result.similar_heading":"Most similar","result.similar_none":"Nothing similar found.","result.twin":"Near twin","result.twin_text":"This looks the same as {name}. You can still create it.","result.earlier.one":"1 earlier run in the last {days} days looks like this.","result.earlier.other":"{n} earlier runs in the last {days} days look like this.","result.earlier_unavailable":"Earlier runs could not be counted.","result.teaching_yes":"Used for teaching.","result.teaching_no":"Not used for teaching.","result.target_gone":"The target of this capture no longer exists. Reassign it or delete it.","result.create":"Create capture","result.create_pending":"Creating…","result.create_none_hint":"Nothing to save: no pair was found.","result.created":"Saved. It now appears in Review as “{name}”.","result.open_review":"Open Review","result.delete":"Delete capture","result.reassign":"Reassign capture…","capdel.title":"Delete this capture?","capdel.body":"It is removed from PowerGuesser and no longer teaches it. Your power data is not changed.","capdel.cta":"Delete capture","capdel.cancel":"Keep capture","capdel.pending":"Deleting…","capre.title":"Reassign capture","capre.body":"Choose the target this capture should teach.","capre.cta":"Reassign capture","capre.cancel":"Keep assignment","capre.pending":"Reassigning…","toast.capture_created":"Capture saved for “{name}”.","toast.capture_deleted":"Capture deleted.","toast.capture_reassigned":"Capture reassigned to “{name}”.","dev.heading_count":"Devices ({n})","dev.note":"Confirmed devices with their validation and drift status. Pending updates can be accepted or discarded here, and candidates can be merged into a device.","dev.empty.heading":"No confirmed devices yet","dev.empty.body":"Confirm a candidate in Review and it appears here.","dev.error_heading":"Could not load devices","dev.detail_empty":"Select a device to see its details.","dev.chip.unvalidated":"Unvalidated","dev.chip.validated_session":"Validated (plug session)","dev.chip.validated_class":"Validated (peer plugs)","dev.chip.drift":"Drift detected","dev.row.error":"Energy error {pct} %","dev.row.no_figure":"No validation figure yet","dev.figure.validated":"Energy error {pct} % against real plug measurements","dev.figure.unvalidated":"Unvalidated: no validation has passed yet. Its estimates are provisional.","dev.val.heading":"Validation","dev.val.error":"Energy error","dev.val.basis.plug_session":"Measured in a plug session from {from} to {to}.","dev.val.basis.class_holdout":"Median of {peers} comparable plug devices (class {class}) over the latest 7-day holdout window.","dev.val.nde":"Normalised error (NDE)","dev.val.mae":"Mean absolute error","dev.val.baseline":"Baseline NDE (constant-power guess)","dev.val.events":"Plug events measured","dev.val.holdout":"Holdout window","dev.val.cutoff":"Trained up to","dev.val.unvalidated_heading":"Unvalidated","dev.val.unvalidated_body":"No plug measurement has confirmed this device yet, so its estimates are provisional.","dev.val.split":"Consistency check on the learning data: {pct} % energy difference. This is not measured accuracy.","val.excluded.one":"1 run excluded from learning. Validation figures are not affected.","val.excluded.other":"{n} runs excluded from learning. Validation figures are not affected.","drift.heading":"Drift","drift.none":"No drift detected.","drift.insufficient":"Not enough evidence to judge drift.","drift.since":"Since {date}","drift.reason.match_score_low":"Detections match the learned pattern less well than before.","drift.reason.edges_refused":"More steps than before are being refused.","drift.reason.validation_error_rising":"The error against real plug measurements is rising.","drift.reason.unknown":"Reason: {code}","report.heading":"Latest validation report","report.run_at":"Report from {when}","report.state.none":"No report","report.state.refused":"Refused","report.state.not_passed":"Measured, did not pass","report.state.passed":"Passed","report.none":"No validation report yet. Run the run_validation action in Home Assistant to create one.","report.refused":"The latest validation run was refused: {reason}","report.reason.no_shadow_set":"there is no learned data set to validate yet. Run learning first.","report.reason.grid_mismatch":"the meter's sample interval changed since learning.","report.reason.event_types_mismatch":"the enabled event types changed since learning.","report.reason.insufficient_data":"there is not enough data: at least {min_usable_days} usable days and {min_covered_holdout_days} covered holdout days are needed.","report.reason.unknown":"reason code {code}.","report.not_passed":"Plug devices measured: {n}. None passed the bars, so every estimate stays unvalidated.","report.passed":"Plug devices measured: {n}, passed: {p}.","report.classes_passed":"Classes passing: {p} of {n}","report.sessions_passed":"Sessions passed: {p} of {n}","report.show":"Show report details","report.hide":"Hide report details","report.classes":"Classes","report.classes_none":"No class has a figure.","report.col.class":"Class","report.col.peers":"Peers","report.col.passing":"Passing","report.col.median":"Median error","report.col.max":"Largest error","report.col.result":"Result","report.col.device":"Device","report.col.window":"Window","report.col.error":"Energy error","report.result.pass":"Passed","report.result.fail":"Did not pass","report.session_reason.insufficient_data":"Not enough data","report.session_reason.model_error":"Model error","report.session_reason.unknown":"reason code {code}.","report.sessions":"Plug sessions","report.sessions_none":"No plug sessions.","report.thresholds":"Pass bars","report.th.max_device_error_pct":"Largest energy error for a device","report.th.min_events_pass":"Plug events needed to pass","report.th.min_events_figure":"Plug events needed for a figure","report.th.min_usable_days":"Usable days needed","report.th.min_covered_holdout_days":"Covered holdout days needed","report.th.class_min_passing":"Passing peers needed per class","report.th.class_max_median_pct":"Largest class median error","report.th.class_max_peer_pct":"Largest single peer error","report.holdout":"Holdout window","report.cutoff":"Trained up to","prop.heading":"Update available","prop.source.learning":"From a learning run","prop.source.capture":"From your captures","prop.source.merge":"From a merge","prop.source.unknown":"From another source ({code})","prop.intro":"PowerGuesser proposes new detection parameters for this device. Nothing changes until you accept. The device keeps its sensors, entity IDs and energy total.","prop.score":"Validation-day score","prop.active":"Active version","prop.proposed":"Proposed version","prop.change":"Change","prop.score_note":"Both versions were replayed on the validation days of the same learning run. This is a no-regression check, not measured accuracy.","prop.score_basis_unknown":"Score basis: {code}. This is a consistency check, not measured accuracy.","prop.ev.heading":"What this update is based on","prop.ev.proposed_at":"Proposed","prop.ev.captures":"Captured runs used","prop.ev.merged":"Merged from","prop.ev.added":"Runs added","prop.validation_note":"Validation against real plug measurements belongs to the active version and is not changed by this proposal.","prop.reversible":'The previous version is kept. Restore it in the device options under "Restore an earlier parameter version".',"prop.discard_hint":"Discarding keeps the active version. A later learning run or capture can propose again.","prop.accept":"Accept update","prop.accept_pending":"Accepting…","prop.discard":"Discard update","prop.discard_pending":"Discarding…","chip.update_available":"Update available","toast.prop_accepted":"Update accepted for “{name}”.","toast.prop_discarded":"Update for “{name}” discarded.","banner.prop_stale":"This update changed or is no longer available because a newer one replaced it. Reload the device, then try again.","banner.prop_stale_action":"Reload device","toast.occ_dismissed":"Run from {when} dismissed.","toast.occ_dismissed_low":"Run from {when} dismissed. Runs are now below the recommended minimum, see the note under Recent runs.","toast.occ_restored":"Run restored.","banner.occ_stale":"This run is no longer listed because the evidence was recomputed. Reload to see the current runs.","banner.occ_stale_action":"Reload runs","action.merge_device":"Merge into device…","chip.merge_pending":"Merge pending","chip.merge_returned":"Merge not applied","mrg.dev.open":"Add a candidate…","mrg.dev.title":"Add candidates to {name}","mrg.dev.body":"PowerGuesser refits this device with the runs of the candidates you select and checks the result on held-out days. Nothing changes now: if the refit passes, it appears on this page as an update you can accept or discard. The selected candidates are hidden from Review while the merge is pending.","mrg.dev.field":"Candidates to add to this device","mrg.dev.none":"No candidate can be added right now. Only switched candidates that are visible in Review and not already pending a merge can be added.","mrg.dev.replace_note":"A merge is already pending for this device. Starting another one refits with all pending candidates and replaces the open proposal.","mrg.dev.cta":"Start merge","mrg.dev.cancel":"Cancel merge","mrg.dev.pending":"Starting merge…","mrg.cand.title":"Merge {name} into a device","mrg.cand.body":"PowerGuesser refits the device you pick with this candidate's runs and checks the result on held-out days. Nothing changes now: if the refit passes, it appears on the device as an update you can accept or discard. This candidate is hidden from Review while the merge is pending. To combine candidates with each other, use Merge candidates instead.","mrg.cand.field":"Device","mrg.cand.none":"No confirmed switched device is available. Confirm a candidate as a device first.","mrg.cand.none_selected":"Select a device.","mrg.cand.cta":"Start merge","mrg.cand.cancel":"Cancel merge","mrg.cand.pending":"Starting merge…","mrg.open_device":"Open device","toast.mrg_started":"Merge started. “{name}” is hidden from Review until the result is ready.","toast.mrg_started_device":"Merge of “{name}” into “{device}” started. Review the proposal on the device page.","banner.mrg_start_stale":"A candidate or this device changed while you were choosing. Reload, then try again.","mrg.review_note.one":"1 candidate is hidden while its merge into a device is pending. It returns here if the merge does not go ahead.","mrg.review_note.other":"{n} candidates are hidden while their merge into a device is pending. They return here if the merge does not go ahead.","mrg.pend.heading":"Merge in progress","mrg.pend.body":"PowerGuesser is refitting this device with the runs of the candidates below. This can take several minutes. Nothing about the device has changed. If the result passes the checks, it appears here as an update you can accept.","mrg.pend.list_label":"Candidates in this merge","mrg.pend.outcome_hint":"If a check fails, the candidates return to Review with the reason.","prop.intro_merge":"You asked to merge candidates into this device. PowerGuesser refitted it with their runs and proposes the result. Nothing changes until you accept. The candidates stay hidden from Review until then. The device keeps its sensors, entity IDs and energy total.","prop.score_note.merge_holdout":"Both versions were replayed on the same {days} held-out days, which the refit never saw. This is a no-regression check, not measured accuracy.","prop.mrg.heading":"What this merge changes","prop.mrg.runs.one":"1 run","prop.mrg.runs.other":"{n} runs","prop.mrg.range":"{first} to {last}","prop.mrg.dup":"Already counted","prop.mrg.kept":"Current runs still claimed","prop.mrg.kept_value":"{x} of {y}","prop.mrg.cutoff":"Fitted on data before","prop.mrg.cutoff_note":"The last {days} days were held out and never used to fit.","prop.mrg.checks":"This update was only proposed because it passed the quality gate, the comparison with the current version on the same days, and the check that the device's current runs are still matched.","prop.mrg.plug_notice":"The plug link may drop or change with this merge. Accepting ends the current plug validation session, as any new version does. Check the link afterwards.","prop.mrg.multimodal_notice":"The runs being added look like two different modes. Merging them may blur this device's model. Check the score change before you accept.","prop.mrg.undo_hint":"After you accept, you can undo this merge on this page while no newer version is active. The candidates then return to Review.","prop.mrg.discard_hint":"Discarding returns the candidates to Review with the reason. The device stays as it is.","toast.mrg_accepted":"Merge accepted for “{name}”.","toast.mrg_discarded":"Merge for “{name}” discarded. The candidates are back in Review.","mrg.undo.heading":"Last merge","mrg.undo.body":"Merged on {when}:","mrg.undo.body_nonames":"Merged on {when}.","mrg.undo.list_label":"Merged candidates","mrg.undo.hint":"Undoing restores the version from before the merge, removes the merged names from this device and returns the candidates to Review. Sensors, entity IDs and the energy total stay.","mrg.undo.open":"Undo merge…","mrg.undo.blocked":"Newer versions exist; roll back those first, then undo the merge.","mrg.undo.title":"Undo the merge into “{name}”?","mrg.undo.dialog_body":"This restores the parameter version from before the merge and removes the merged names from this device. The candidates return to Review. Nothing is deleted: versions, sensors, entity IDs, the energy total and the candidates' runs are kept. A later merge needs a new refit and a new proposal.","mrg.undo.cta":"Undo merge","mrg.undo.cancel":"Keep merge","mrg.undo.pending":"Undoing…","toast.mrg_undone":"Merge undone for “{name}”. The candidates are back in Review.","banner.mrg_undo_stale":"This merge can no longer be undone because the device changed. Reload the device to see its current state.","banner.mrg_undo_blocked":"Newer versions exist; roll back those first, then undo the merge.","mrg.out.title":"Merge into “{device}” not applied","mrg.out.title_noname":"Merge not applied","mrg.out.scores":"Active {current}, refit {new}","mrg.out.reason.gate_failed":"The refit did not pass the quality gate. The device was not changed.","mrg.out.reason.ab_failed":"On the same held-out days the refit scored worse than the current version. The device was not changed.","mrg.out.reason.retention_failed":"The refit would have stopped matching too many of the device's current runs. The device was not changed.","mrg.out.reason.refit_error":"The refit failed with an error. The device was not changed. Try again later; the Home Assistant log has details.","mrg.out.reason.discarded":"You discarded the proposed merge. The device was not changed.","mrg.out.reason.target_gone":"The target device was retired, deleted or is no longer confirmed.","mrg.out.reason.run_dismissed":"A run used by this merge was dismissed, so the proposal was withdrawn. Merge again to refit without it.","mrg.out.reason.undone":"The merge into this device was undone. This candidate is back in Review.","mrg.out.reason.insufficient_data":"There was not enough data before and during the held-out days to check the refit. The device was not changed. Try again when more days are recorded.","mrg.out.reason.unknown":"Merge not applied ({code}). The device was not changed."};var jr={"app.title":"PowerGuesser","nav.menu":"Seitenleiste öffnen","nav.back":"Zurück zu den Kandidaten","nav.refresh":"Kandidaten aktualisieren","common.na":"n. v.","common.loading":"Wird geladen","list.heading_count":"Kandidaten ({n})","list.note":"Sortiert nach dem Anteil der unerklärten Energie, den sie erklären. Die Werte sind lokale Konsistenzprüfungen, keine gemessene Genauigkeit.","list.truncated":"{shown} von {total} Kandidaten angezeigt.","candidate.unnamed":"Unbenannter Kandidat","row.share":"{pct} % der Restenergie","row.examples.one":"1 erfasstes Beispiel","row.examples.other":"{n} erfasste Beispiele","row.runs.one":"1 Lauf","row.runs.other":"{n} Läufe","chip.preview":"Vorschau","chip.capture":"Aus Erfassungen","chip.overlaps":"Überschneidet sich mit {device}","chip.overlaps_unknown":"Überschneidet sich mit einem bestätigten Gerät","chip.similar_dismissed":"Ähnlich zu einem verworfenen Kandidaten","chip.merged":"{n} zusammengeführt","chip.plug_session":"Steckdosen-Sitzung aktiv","detail.empty":"Kandidaten auswählen, um die Belege zu sehen.","detail.share_validated":"Erklärt {train} % der Restenergie (Training {train} %, Validierung {val} %)","detail.share_preview":"Erklärt {train} % der Restenergie","detail.examples.one":"Basiert auf 1 erfasstem Beispiel","detail.examples.other":"Basiert auf {n} erfassten Beispielen","detail.preview_note":"Vorschau, noch nicht validiert: basiert auf weniger als 21 Tagen Daten. Die Schätzungen sind vorläufig.","action.confirm":"Als Gerät bestätigen","action.rename":"Kandidat umbenennen","action.merge":"Kandidaten zusammenführen…","action.dismiss":"Kandidat verwerfen","evidence.heading":"Belege","evidence.caveat":"Heuristiken, keine Genauigkeit","evidence.pending":"Die Belege werden im Hintergrund berechnet. In einigen Minuten erneut prüfen.","evidence.pending_action":"Erneut prüfen","evidence.failed":"Belege nicht verfügbar, neuer Versuch beim nächsten Lernlauf.","evidence.recomputing":"Verworfene Läufe sind aus Läufen, Zählungen und Heatmap bereits ausgeschlossen. Die gespeicherten Werte werden nach einem Verwerfen oder Wiederherstellen im Hintergrund aktualisiert; einige Werte ändern sich erst danach.","ov.runs":"Läufe","ov.captured":"Erfasst","ov.first":"Erster Lauf","ov.last":"Letzter Lauf","ov.observed":"Beobachtete Tage","ov.observed_value":"{observed} von {days}","ov.tz":"Zeitzone","runs.heading":"Letzte Läufe, neueste zuerst","runs.none":"Noch keine Läufe","runs.col.when":"Zeitpunkt","runs.col.duration":"Dauer","runs.col.step":"Sprung","runs.col.energy":"Energie","runs.col.source":"Quelle","runs.source.detected":"Erkannt","runs.source.captured":"Erfasst","runs.source.captured_unmatched":"Erfasst, von der Erkennung nicht gefunden","runs.more":"…und {n} weitere","runs.show_all":"Alle {n} anzeigen","runs.show_less":"Weniger anzeigen","runs.col.action":"Aktion","runs.all_dismissed":"Alle Läufe sind verworfen. Unter „Verworfen“ wiederherstellen, um sie wieder zu verwenden.","rhythm.heading":"Rhythmus","rhythm.too_few":"Noch zu wenige Läufe ({n} von {min} nötig)","rhythm.freq":"Häufigkeit","rhythm.freq_value":"etwa {perDay} pro Tag ({perWeek} pro Woche)","rhythm.tod":"Tageszeit","rhythm.tod_range":"meist {from}–{to}","rhythm.tod_none":"keine feste Tageszeit","rhythm.weekdays":"Wochentage","rhythm.weekdays_top":"meist {days}","rhythm.weekdays_flat":"über die Woche verteilt","rhythm.gap":"Typischer Abstand","rhythm.basis":"Aus {n} Läufen über {d} beobachtete Tage","profile.heading":"Profil","profile.step":"Typischer Sprung","profile.duration":"Typische Dauer","profile.per_run":"Energie pro Lauf","profile.per_day":"Energie pro Tag","profile.phase":"Phase","hints.heading":"Hinweise (Heuristik)","hints.none":"Keine ausgelöst","hint.few_runs":"Wenige Läufe ({n})","hint.wide_step_spread":"Sprunghöhe schwankt stark","hint.short_coverage":"Kurze Abdeckung ({d} beobachtete Tage)","hint.unknown":"Weiterer Hinweis ({code})","confirm.title":"Gerät bestätigen","confirm.body":"Beim Bestätigen entsteht ein Gerät mit Leistungs- und Energiesensoren, die PowerGuesser lokal schätzt.","confirm.field":"Gerätename","confirm.warn_preview":"Nicht validiert: Dieser Kandidat basiert auf weniger als 21 Tagen Daten. Seine Schätzungen sind vorläufig.","confirm.warn_gate":"Vorschau aus Erfassungen: {runs}; zum Bestätigen sind mindestens {required} nötig, oder „Trotzdem bestätigen“ ankreuzen.","runs_captured.one":"1 erfasster Lauf","runs_captured.other":"{n} erfasste Läufe","confirm.anyway":"Trotzdem bestätigen","confirm.cta":"Gerät bestätigen","confirm.cancel":"Bestätigung abbrechen","confirm.pending":"Wird bestätigt…","rename.title":"Kandidat umbenennen","rename.field":"Name","rename.first_seen":"Zuerst erkannt als: {label}","rename.cta":"Name speichern","rename.cancel":"Umbenennen abbrechen","rename.pending":"Name wird gespeichert…","name.invalid":"Einen Namen mit 1 bis 64 Zeichen ohne Steuerzeichen eingeben.","merge.title":"In {name} zusammenführen","merge.body":"Die ausgewählten Kandidaten werden in diesen zusammengeführt. Sie erscheinen nicht mehr in der Liste, und spätere Lernläufe ordnen sie diesem Kandidaten zu. Die gezeigten Anteile und Werte aktualisieren sich beim nächsten Lernlauf.","merge.field":"Kandidaten, die hier hinein zusammengeführt werden","merge.none_selected":"Mindestens einen Kandidaten auswählen.","merge.cta":"Kandidaten zusammenführen","merge.cancel":"Zusammenführen abbrechen","merge.pending":"Wird zusammengeführt…","dismiss.title":"{name} verwerfen?","dismiss.body":"Er verschwindet aus dieser Liste und kann hier nicht wiederhergestellt werden.","dismiss.cta":"Kandidat verwerfen","dismiss.cancel":"Kandidat behalten","dismiss.pending":"Wird verworfen…","occ.dismiss":"Lauf verwerfen","occ.dismiss_aria":"Lauf vom {when} verwerfen","occ.dismiss_pending":"Wird verworfen…","occ.undo":"Rückgängig","occ.restore":"Lauf wiederherstellen","occ.restore_aria":"Lauf vom {when} wiederherstellen","occ.restore_pending":"Wird wiederhergestellt…","occ.section":"Verworfen ({n})","occ.list_label":"Verworfene Läufe ({n})","occ.global_note":"Verworfene Läufe werden für alle Kandidaten und Geräte von Lernen, Neuanpassungen und LLM-Beispielen ausgeschlossen, nicht nur für diesen. Sie bleiben im Puffer, und Validierungswerte ändern sich nicht.","occ.from_here":"Hier verworfen","occ.from_other":"Verworfen bei {name}","occ.from_gone":"Verworfen bei einem Kandidaten oder Gerät, das es nicht mehr gibt","occ.below_min.one":"Zu wenige Läufe bleiben nach diesem Verwerfen: 1, weniger als die {min} für verlässliche Ergebnisse. Läufe wiederherstellen oder auf weitere warten.","occ.below_min.other":"Zu wenige Läufe bleiben nach diesem Verwerfen: {n}, weniger als die {min} für verlässliche Ergebnisse. Läufe wiederherstellen oder auf weitere warten.","occcfm.title":"Die mit Steckdose beschriftete Erfassung vom {when} verwerfen?","occcfm.body":"Dieser Lauf ist eine mit einer Steckdose beschriftete Erfassung und damit gemessene Referenz. Verwerfen schließt ihn für alle Kandidaten und Geräte von Lernen, Neuanpassungen und LLM-Beispielen aus. Er bleibt im Puffer, Validierungswerte ändern sich nicht, und unter „Verworfen“ lässt er sich wiederherstellen.","occcfm.cta":"Lauf verwerfen","occcfm.cancel":"Lauf behalten","toast.confirmed":"„{name}“ als Gerät bestätigt.","toast.renamed":"Umbenannt in „{name}“.","toast.merged":"Kandidaten in „{name}“ zusammengeführt.","toast.dismissed":"„{name}“ verworfen.","banner.reload_required":"PowerGuesser wurde aktualisiert. Die Seite neu laden, um die neue Version zu verwenden.","banner.reload_action":"Seite neu laden","banner.offline":"Verbindung zu Home Assistant unterbrochen. Aktionen sind bis zur Wiederherstellung nicht verfügbar.","banner.conflict":"Dieser Kandidat hat sich geändert oder ist nicht mehr verfügbar, weil ein Lernlauf ihn ersetzt hat. Liste neu laden und erneut versuchen.","banner.conflict_action":"Liste neu laden","error.generic":"Die Aktion ist fehlgeschlagen. Erneut versuchen. ({code})","error.not_loaded":"PowerGuesser läuft nicht. Die Integration neu laden und erneut versuchen.","error.load_heading":"Kandidaten konnten nicht geladen werden","error.load_body":"Prüfen, ob PowerGuesser geladen und die Verbindung zu Home Assistant aktiv ist, dann erneut versuchen.","error.retry":"Erneut versuchen","empty.heading":"Noch keine Kandidaten zur Prüfung","empty.body":"Zuerst einen Lernlauf starten. Kandidaten erscheinen hier, sobald ein Lernlauf wiederkehrende Lasten gefunden hat.","orphans.one":"1 erfasster Lauf hat kein Ziel mehr. Mit den PowerGuesser-Erfassungsaktionen neu zuordnen oder löschen.","orphans.other":"{n} erfasste Läufe haben kein Ziel mehr. Mit den PowerGuesser-Erfassungsaktionen neu zuordnen oder löschen.","forbidden.heading":"Administratorzugriff erforderlich","forbidden.body":"Nur Administratoren können PowerGuesser-Kandidaten prüfen.","chart.unit":"W","chart.gap_legend":"Keine Daten","traces.heading":"Leistungsverläufe","traces.intro":"Rohe Leistung rund um jeden Lauf, beginnend beim Einschaltsprung, um zu beurteilen, ob die Läufe einander ähneln.","traces.load":"Leistungsverläufe laden","traces.hide":"Leistungsverläufe ausblenden","traces.need_evidence":"Verfügbar, sobald die Belege bereit sind.","traces.view_multiples":"Einzelverläufe","traces.view_overlay":"Überlagerung","traces.shown":"{shown} von {total} gespeicherten Läufen angezeigt, neueste zuerst.","traces.all.one":"Der einzige gespeicherte Lauf wird angezeigt.","traces.all.other":"Alle {n} gespeicherten Läufe werden angezeigt.","traces.more.one":"1 weiteren laden","traces.more.other":"{n} weitere laden","traces.loading_more":"Wird geladen…","traces.scale":"Gleicher Maßstab in jedem Feld: 0 bis {x} seit dem Einschalten, 0 bis {y} W.","traces.axis_x":"Zeit seit dem Einschalten","traces.none":"Noch keine Läufe zum Anzeigen. Neue Läufe erscheinen hier, sobald PowerGuesser dieses Muster erneut erkennt.","traces.aged_tile":"Leistungsdaten sind aus dem Puffer gealtert","traces.aged_all":"Für keinen dieser Läufe sind noch Leistungsdaten im 90-Tage-Puffer vorhanden.","traces.gaps":"Datenlücke","traces.error":"Die Leistungsverläufe konnten nicht geladen werden.","traces.tile_label":"Lauf {when}: {duration}, {step}, Spitze {peak}","traces.overlay_label":"{n} Läufe überlagert, Spitze bis {peak}","traces.overlay_dismiss_hint":"Zum Verwerfen eines Laufs „Einzelverläufe“ oder „Letzte Läufe“ verwenden.","traces.dismissed_note.one":"1 verworfener Lauf ist hier ausgeblendet. Siehe „Verworfen“ unter „Letzte Läufe“.","traces.dismissed_note.other":"{n} verworfene Läufe sind hier ausgeblendet. Siehe „Verworfen“ unter „Letzte Läufe“.","traces.all_dismissed":"Alle gespeicherten Läufe sind verworfen.","traces.no_loaded_runs":"Es sind keine geladenen Läufe mehr übrig; die übrigen sind verworfen. Erneut laden, um die aktuellen Läufe zu lesen.","heat.heading":"Wochentag und Uhrzeit","heat.caption.one":"1 erkannter Lauf nach Wochentag und Startstunde ({tz}). Erfasste Läufe, die die Erkennung verpasst hat, werden nicht mitgezählt.","heat.caption.other":"{n} erkannte Läufe nach Wochentag und Startstunde ({tz}). Erfasste Läufe, die die Erkennung verpasst hat, werden nicht mitgezählt.","heat.table_label":"Erkannte Läufe nach Wochentag und Startstunde","heat.corner":"Wochentag und Uhrzeit","heat.cell.one":"{day} {from}–{to}: 1 Lauf","heat.cell.other":"{day} {from}–{to}: {n} Läufe","heat.legend":"Läufe in dieser Stunde","heat.none":"Noch keine erkannten Läufe, daher gibt es nichts darzustellen. Die Heatmap füllt sich, sobald PowerGuesser Läufe erkennt.","heat.unavailable":"Die Heatmap ist erst verfügbar, wenn die Belege neu berechnet wurden.","tab.label":"Bereiche","tab.review":"Prüfung","tab.capture":"Erfassung","tab.devices":"Geräte","nav.refresh_tab":"Ansicht aktualisieren","nav.back_devices":"Zurück zu den Geräten","nav.back_compare":"Zurück zu {name}","group.candidates":"Kandidaten","group.devices":"Geräte","kind.switched":"Schaltend","kind.program":"Programm","compare.kind_candidate":"Kandidat","compare.kind_device":"Gerät","action.compare":"Vergleichen mit…","compare.title":"{name} vergleichen mit…","compare.body":"Einen Kandidaten oder ein bestätigtes Gerät auswählen.","compare.cta":"Vergleich anzeigen","compare.cancel":"Vergleich abbrechen","compare.none_selected":"Ein Element zum Vergleichen auswählen.","compare.empty":"Noch nichts zum Vergleichen vorhanden. Auf der Registerkarte Erfassung ein neues Gerät erfassen oder warten, bis PowerGuesser weitere Kandidaten findet.","compare.heading":"Vergleich","compare.change":"Vergleich ändern…","compare.close":"Vergleich schließen","compare.trace_heading":"Median-Leistungsverlauf","compare.legend.one":"{side}: {name}, 1 Lauf","compare.legend.other":"{side}: {name}, Median aus {n} Läufen","compare.band_note":"Band: 10. bis 90. Perzentil der Läufe (flächig für A, schraffiert für B).","compare.no_band":"Zu wenige Läufe für ein Band.","compare.no_trace":"Kein Verlauf verfügbar.","compare.aligned":"Am Einschaltsprung ausgerichtet.","compare.chart_label":"Median-Verläufe von {a} und {b}, am Einschaltsprung ausgerichtet","compare.diff_heading":"Unterschiede","compare.diff_note":"Unterschied ist B minus A.","compare.col_metric":"Messgröße","compare.col_diff":"Unterschied","compare.runs_per_day":"Läufe pro Tag","compare.pattern_heading":"Muster","compare.not_comparable":"nicht vergleichbar","compare.step_note":"Der Sprung eines schaltenden Geräts ist sein Einschaltsprung, der eines Programms sein Plateau; beide sind nicht vergleichbar.","compare.state_none":"Für {name} liegen noch keine Belege vor.","compare.state_pending":"Die Belege für {name} werden noch berechnet.","compare.state_failed":"Die Belege für {name} sind nicht verfügbar.","compare.error":"Der Vergleich konnte nicht geladen werden.","cap.heading":"Erfassung","cap.target.heading":"Erfassungsziel","cap.target.field":"Erfassen für","cap.target.choose":"Ziel auswählen","cap.target.new":"Neues Gerät…","cap.target.hint":"Das Ziel vor Vorschau oder Start auswählen, damit es nicht als sein eigener Zwilling gemeldet wird.","cap.live.heading":"Live-Erfassung","cap.live.idle":"Das Gerät einschalten, „Erfassung starten“ betätigen und nach dem Ausschalten „Erfassung beenden“ betätigen.","cap.start":"Erfassung starten","cap.start_pending":"Wird gestartet…","cap.stop":"Erfassung beenden","cap.stop_pending":"Wird beendet…","cap.cancel":"Erfassung abbrechen","cap.live.recording":"Aufnahme seit {time}. Nach dem Ausschalten des Geräts „Erfassung beenden“ betätigen. Sie endet nach {min} Min. von selbst.","cap.live.target_for":"Erfassung für {name}.","cap.live.settling":"Beendet. Das Abwarten des Ergebnisses dauert 1 bis 3 Minuten.","cap.live.state.recording":"Aufnahme läuft","cap.live.state.resolving":"Wird abgewartet","cap.live.state.done":"Abgeschlossen","cap.live.state.failed":"Fehlgeschlagen","cap.live.state.cancelled":"Abgebrochen","cap.live.state.interrupted":"Unterbrochen","cap.live.failed.no_off_edge":"Es wurde kein Ausschalten gefunden. Möglicherweise lief das Gerät noch, als die Erfassung endete.","cap.live.failed.no_edge_pair":"Es wurde kein Paar aus Ein- und Ausschalten gefunden.","cap.live.failed.timeout":"Die Erfassung ist abgelaufen und wurde automatisch beendet.","cap.live.failed.restart":"Home Assistant wurde während der Erfassung neu gestartet.","cap.live.failed.metered_or_flat":"Der Lauf ist bereits durch ein gemessenes Gerät abgedeckt und hinterlässt keinen Schritt in der unerklärten Leistung.","cap.live.failed.generic":"Die Erfassung wurde nicht abgeschlossen ({code}).","cap.live.busy_elsewhere":"Es ist bereits eine Erfassung offen. Vor einer neuen Erfassung beenden oder abbrechen.","cap.live.none":"Noch keine Erfassung. Eine Live-Erfassung starten, dann erscheint hier das abgeschlossene Ergebnis.","cap.err.invalid_window":"Das Ende muss nach dem Beginn liegen.","cap.err.future_end":"Das Ende liegt in der Zukunft.","cap.err.window_too_long":"Das Fenster ist länger als {max_hours} Stunden.","cap.err.too_short_for_rate":"Das Fenster ist kürzer als {min_seconds} Sekunden und für diesen Zähler zu kurz.","cap.err.interval_too_coarse":"Das Messintervall dieses Zählers ist zu grob, um Sprünge zu erkennen.","cap.err.outside_buffer":"Das Fenster liegt außerhalb der gespeicherten Leistungsdaten.","cap.err.across_gap":"Das Fenster enthält fehlende Leistungsdaten.","cap.err.ambiguous_local_time":"Diese Ortszeit kommt wegen einer Zeitumstellung zweimal vor. Eine Zeit außerhalb der doppelten Stunde wählen.","cap.err.nonexistent_local_time":"Diese Ortszeit gibt es wegen einer Zeitumstellung nicht.","cap.err.name":"Einen Gerätenamen für das neue Gerät eingeben.","cap.err.target":"Das Ziel existiert nicht mehr. Ein anderes auswählen.","cap.err.store_full":"Der Erfassungsspeicher ist voll mit Lernerfassungen. Zuerst eine löschen.","chart.empty":"Keine Leistungsdaten in diesem Zeitraum. Einen anderen Zeitraum wählen oder mit „Früher“ und „Später“ blättern.","chart.residual_name":"Unerklärte Leistung","chart.residual_summary":"Unerklärte Leistung, {from} bis {to}: {min} bis {max} W.","chart.residual_gaps.one":"1 Datenlücke.","chart.residual_gaps.other":"{n} Datenlücken.","chart.error":"Die Leistungsdaten konnten nicht geladen werden.","chart.loaded_at":"Geladen um {time}","chart.stale_buffer":"Der neueste Messwert stammt von {when}. PowerGuesser erhält derzeit möglicherweise keine Leistungsdaten.","win.heading":"Vergangenes Fenster auswählen","win.intro":"Den Zeitraum markieren, in dem das Gerät lief. PowerGuesser rastet auf die echten Ein- und Ausschaltsprünge ein.","win.range_label":"Zeitraum","win.earlier":"Früher","win.later":"Später","win.buffer_start":"Die gespeicherten Leistungsdaten beginnen {when}.","win.loading_range":"{range} wird geladen…","win.arm":"Fenster auswählen","win.disarm":"Auswahl beenden","win.armed_hint":"Über das Diagramm ziehen, um das Fenster zu markieren.","win.zoom_hint":"Einen Punkt im Diagramm auswählen, um auf 6 Stunden zu zoomen, dann das Fenster markieren.","win.start":"Fensterbeginn","win.end":"Fensterende","win.tz":"Zeiten in {tz}.","win.span":"Ausgewählt: {duration}","win.status_none":"Kein Fenster ausgewählt.","win.status_set":"Fenster ausgewählt: {from} bis {to}, {duration}. Griffe oder Zeiten anpassen, dann die Vorschau ansehen.","win.too_short_drag":"Die Auswahl war zu kurz. Einen längeren Bereich ziehen.","win.handle_start":"Griff für den Fensterbeginn","win.handle_end":"Griff für das Fensterende","win.clear":"Auswahl löschen","win.preview":"Eingerastetes Fenster ansehen","win.preview_pending":"Vorschau wird erstellt…","win.stale":"Das Fenster hat sich seit der Vorschau geändert. Vor dem Erstellen die Vorschau erneut ansehen.","win.legend_draft":"Ausgewähltes Fenster","result.heading_preview":"Vorschau des eingerasteten Fensters","result.heading_settled":"Letzte Erfassung","result.nothing_saved":"Es wird nichts gespeichert, bevor die Erfassung erstellt wird.","result.stale_chip":"Veraltet","result.resnap_chip":"Einrastung geändert","result.resnap":"Das eingerastete Fenster hat sich während der Prüfung geändert. Das neue Ergebnis prüfen, dann erneut erstellen.","result.verdict.clean":"Sauber","result.verdict.contaminated":"Verunreinigt","result.verdict.ambiguous":"Mehrdeutig","result.verdict.none":"Kein Paar gefunden","result.verdict_text.clean":"Ein klares Paar aus Ein- und Ausschalten. Es kann PowerGuesser etwas beibringen.","result.verdict_text.contaminated":"Es wird wegen der folgenden Punkte nicht zum Lernen verwendet.","result.verdict_text.ambiguous":"Zwei Paare passen etwa gleich gut, daher wird es nicht zum Lernen verwendet. Ein engeres Fenster um den gemeinten Lauf zeichnen.","result.flag.inside_edges":"Innerhalb des Laufs gibt es weitere Sprünge.","result.flag.magnitude_mismatch":"Ein- und Ausschaltsprung unterscheiden sich in der Größe.","result.flag.timing_pm_1_sample":"Der Zeitpunkt ist um etwa einen Messwert unsicher.","result.on":"Eingeschaltet","result.off":"Ausgeschaltet","result.window_echo":"Gewähltes Fenster: {from} bis {to}","result.similar_heading":"Am ähnlichsten","result.similar_none":"Nichts Ähnliches gefunden.","result.twin":"Fast identisch","result.twin_text":"Das sieht genauso aus wie {name}. Es kann trotzdem erstellt werden.","result.earlier.one":"1 früherer Lauf in den letzten {days} Tagen sieht so aus.","result.earlier.other":"{n} frühere Läufe in den letzten {days} Tagen sehen so aus.","result.earlier_unavailable":"Frühere Läufe konnten nicht gezählt werden.","result.teaching_yes":"Wird zum Lernen verwendet.","result.teaching_no":"Wird nicht zum Lernen verwendet.","result.target_gone":"Das Ziel dieser Erfassung existiert nicht mehr. Neu zuordnen oder löschen.","result.create":"Erfassung erstellen","result.create_pending":"Wird erstellt…","result.create_none_hint":"Nichts zu speichern: Es wurde kein Paar gefunden.","result.created":"Gespeichert. Es erscheint jetzt unter Prüfung als „{name}“.","result.open_review":"Prüfung öffnen","result.delete":"Erfassung löschen","result.reassign":"Erfassung neu zuordnen…","capdel.title":"Diese Erfassung löschen?","capdel.body":"Sie wird aus PowerGuesser entfernt und lernt nichts mehr. Die Leistungsdaten bleiben unverändert.","capdel.cta":"Erfassung löschen","capdel.cancel":"Erfassung behalten","capdel.pending":"Wird gelöscht…","capre.title":"Erfassung neu zuordnen","capre.body":"Das Ziel auswählen, dem diese Erfassung beigebracht werden soll.","capre.cta":"Erfassung neu zuordnen","capre.cancel":"Zuordnung behalten","capre.pending":"Wird neu zugeordnet…","toast.capture_created":"Erfassung für „{name}“ gespeichert.","toast.capture_deleted":"Erfassung gelöscht.","toast.capture_reassigned":"Erfassung „{name}“ neu zugeordnet.","dev.heading_count":"Geräte ({n})","dev.note":"Bestätigte Geräte mit Validierungs- und Drift-Status. Ausstehende Aktualisierungen lassen sich hier annehmen oder verwerfen, und Kandidaten lassen sich in ein Gerät zusammenführen.","dev.empty.heading":"Noch keine bestätigten Geräte","dev.empty.body":"Einen Kandidaten unter Prüfung bestätigen, dann erscheint er hier.","dev.error_heading":"Geräte konnten nicht geladen werden","dev.detail_empty":"Ein Gerät auswählen, um Details zu sehen.","dev.chip.unvalidated":"Nicht validiert","dev.chip.validated_session":"Validiert (Steckdosen-Sitzung)","dev.chip.validated_class":"Validiert (Vergleichssteckdosen)","dev.chip.drift":"Drift erkannt","dev.row.error":"Energiefehler {pct} %","dev.row.no_figure":"Noch keine Validierungswerte","dev.figure.validated":"Energiefehler {pct} % gegenüber echten Steckdosenmessungen","dev.figure.unvalidated":"Nicht validiert: Es hat noch keine Validierung bestanden. Die Schätzungen sind vorläufig.","dev.val.heading":"Validierung","dev.val.error":"Energiefehler","dev.val.basis.plug_session":"Gemessen in einer Steckdosen-Sitzung von {from} bis {to}.","dev.val.basis.class_holdout":"Median von {peers} vergleichbaren Steckdosengeräten (Klasse {class}) im letzten 7-Tage-Prüfzeitraum.","dev.val.nde":"Normierter Fehler (NDE)","dev.val.mae":"Mittlerer absoluter Fehler","dev.val.baseline":"Basis-NDE (Konstantleistungs-Schätzung)","dev.val.events":"Gemessene Steckdosen-Ereignisse","dev.val.holdout":"Prüfzeitraum (Holdout)","dev.val.cutoff":"Trainiert bis","dev.val.unvalidated_heading":"Nicht validiert","dev.val.unvalidated_body":"Noch keine Steckdosenmessung hat dieses Gerät bestätigt, daher sind seine Schätzungen vorläufig.","dev.val.split":"Konsistenzprüfung auf den Lerndaten: {pct} % Energieabweichung. Das ist keine gemessene Genauigkeit.","val.excluded.one":"1 Lauf vom Lernen ausgeschlossen. Die Validierungswerte bleiben davon unberührt.","val.excluded.other":"{n} Läufe vom Lernen ausgeschlossen. Die Validierungswerte bleiben davon unberührt.","drift.heading":"Drift","drift.none":"Kein Drift erkannt.","drift.insufficient":"Nicht genug Belege, um Drift zu beurteilen.","drift.since":"Seit {date}","drift.reason.match_score_low":"Erkennungen passen schlechter zum gelernten Muster als zuvor.","drift.reason.edges_refused":"Mehr Sprünge als zuvor werden abgelehnt.","drift.reason.validation_error_rising":"Der Fehler gegenüber echten Steckdosenmessungen steigt.","drift.reason.unknown":"Grund: {code}","report.heading":"Letzter Validierungsbericht","report.run_at":"Bericht vom {when}","report.state.none":"Kein Bericht","report.state.refused":"Abgelehnt","report.state.not_passed":"Gemessen, nicht bestanden","report.state.passed":"Bestanden","report.none":"Noch kein Validierungsbericht. Die Aktion run_validation in Home Assistant ausführen, um einen zu erstellen.","report.refused":"Der letzte Validierungslauf wurde abgelehnt: {reason}","report.reason.no_shadow_set":"es gibt noch keinen gelernten Datensatz zum Validieren. Zuerst einen Lernlauf starten.","report.reason.grid_mismatch":"das Messintervall des Zählers hat sich seit dem Lernen geändert.","report.reason.event_types_mismatch":"die aktivierten Ereignistypen haben sich seit dem Lernen geändert.","report.reason.insufficient_data":"es sind zu wenig Daten vorhanden: mindestens {min_usable_days} nutzbare Tage und {min_covered_holdout_days} abgedeckte Prüftage nötig.","report.reason.unknown":"Grundcode {code}.","report.not_passed":"Gemessene Steckdosengeräte: {n}. Keines hat die Schwellen bestanden, daher bleiben alle Schätzungen nicht validiert.","report.passed":"Gemessene Steckdosengeräte: {n}, bestanden: {p}.","report.classes_passed":"Bestandene Klassen: {p} von {n}","report.sessions_passed":"Bestandene Sitzungen: {p} von {n}","report.show":"Berichtsdetails anzeigen","report.hide":"Berichtsdetails ausblenden","report.classes":"Klassen","report.classes_none":"Für keine Klasse liegt ein Wert vor.","report.col.class":"Klasse","report.col.peers":"Vergleichsgeräte","report.col.passing":"Bestanden","report.col.median":"Medianfehler","report.col.max":"Größter Fehler","report.col.result":"Ergebnis","report.col.device":"Gerät","report.col.window":"Zeitraum","report.col.error":"Energiefehler","report.result.pass":"Bestanden","report.result.fail":"Nicht bestanden","report.session_reason.insufficient_data":"Zu wenig Daten","report.session_reason.model_error":"Modellfehler","report.session_reason.unknown":"Grundcode {code}.","report.sessions":"Steckdosen-Sitzungen","report.sessions_none":"Keine Steckdosen-Sitzungen.","report.thresholds":"Schwellen","report.th.max_device_error_pct":"Größter Energiefehler eines Geräts","report.th.min_events_pass":"Steckdosen-Ereignisse zum Bestehen","report.th.min_events_figure":"Steckdosen-Ereignisse für einen Wert","report.th.min_usable_days":"Nötige nutzbare Tage","report.th.min_covered_holdout_days":"Nötige abgedeckte Prüftage","report.th.class_min_passing":"Nötige bestandene Vergleichsgeräte je Klasse","report.th.class_max_median_pct":"Größter Medianfehler einer Klasse","report.th.class_max_peer_pct":"Größter Einzelfehler eines Vergleichsgeräts","report.holdout":"Prüfzeitraum (Holdout)","report.cutoff":"Trainiert bis","prop.heading":"Aktualisierung verfügbar","prop.source.learning":"Aus einem Lernlauf","prop.source.capture":"Aus Erfassungen","prop.source.merge":"Aus einer Zusammenführung","prop.source.unknown":"Aus einer anderen Quelle ({code})","prop.intro":"PowerGuesser schlägt neue Erkennungsparameter für dieses Gerät vor. Bis zur Annahme ändert sich nichts. Das Gerät behält seine Sensoren, Entitäts-IDs und den Energiezähler.","prop.score":"Score der Validierungstage","prop.active":"Aktive Version","prop.proposed":"Vorgeschlagene Version","prop.change":"Änderung","prop.score_note":"Beide Versionen wurden auf den Validierungstagen desselben Lernlaufs nachgespielt. Das ist eine Prüfung auf Verschlechterung, keine gemessene Genauigkeit.","prop.score_basis_unknown":"Score-Grundlage: {code}. Das ist eine Konsistenzprüfung, keine gemessene Genauigkeit.","prop.ev.heading":"Worauf diese Aktualisierung beruht","prop.ev.proposed_at":"Vorgeschlagen","prop.ev.captures":"Verwendete erfasste Läufe","prop.ev.merged":"Zusammengeführt aus","prop.ev.added":"Hinzugefügte Läufe","prop.validation_note":"Die Validierung gegen echte Steckdosenmessungen gehört zur aktiven Version und wird durch diesen Vorschlag nicht verändert.","prop.reversible":"Die bisherige Version bleibt erhalten. Wiederherstellen über die Geräteoptionen (Eintrag „Restore an earlier parameter version“).","prop.discard_hint":"Beim Verwerfen bleibt die aktive Version bestehen. Ein späterer Lernlauf oder eine Erfassung kann erneut etwas vorschlagen.","prop.accept":"Aktualisierung annehmen","prop.accept_pending":"Wird angenommen…","prop.discard":"Aktualisierung verwerfen","prop.discard_pending":"Wird verworfen…","chip.update_available":"Aktualisierung verfügbar","toast.prop_accepted":"Aktualisierung für „{name}“ angenommen.","toast.prop_discarded":"Aktualisierung für „{name}“ verworfen.","banner.prop_stale":"Diese Aktualisierung hat sich geändert oder ist nicht mehr verfügbar, weil eine neuere sie ersetzt hat. Gerät neu laden und erneut versuchen.","banner.prop_stale_action":"Gerät neu laden","toast.occ_dismissed":"Lauf vom {when} verworfen.","toast.occ_dismissed_low":"Lauf vom {when} verworfen. Die Läufe liegen jetzt unter dem empfohlenen Minimum, siehe Hinweis unter „Letzte Läufe“.","toast.occ_restored":"Lauf wiederhergestellt.","banner.occ_stale":"Dieser Lauf ist nicht mehr aufgeführt, weil die Belege neu berechnet wurden. Neu laden, um die aktuellen Läufe zu sehen.","banner.occ_stale_action":"Läufe neu laden","action.merge_device":"In Gerät zusammenführen…","chip.merge_pending":"Zusammenführung ausstehend","chip.merge_returned":"Zusammenführung nicht übernommen","mrg.dev.open":"Kandidat hinzufügen…","mrg.dev.title":"Kandidaten zu „{name}“ hinzufügen","mrg.dev.body":"PowerGuesser passt dieses Gerät mit den Läufen der ausgewählten Kandidaten neu an und prüft das Ergebnis auf zurückgehaltenen Tagen. Jetzt ändert sich nichts: Besteht die Neuanpassung die Prüfung, erscheint sie auf dieser Seite als Aktualisierung, die sich annehmen oder verwerfen lässt. Die ausgewählten Kandidaten sind in der Prüfung ausgeblendet, solange die Zusammenführung aussteht.","mrg.dev.field":"Kandidaten, die diesem Gerät hinzugefügt werden","mrg.dev.none":"Zurzeit lässt sich kein Kandidat hinzufügen. Nur geschaltete Kandidaten, die in der Prüfung sichtbar sind und nicht bereits auf eine Zusammenführung warten, lassen sich hinzufügen.","mrg.dev.replace_note":"Für dieses Gerät steht bereits eine Zusammenführung aus. Eine weitere passt das Gerät mit allen ausstehenden Kandidaten neu an und ersetzt den offenen Vorschlag.","mrg.dev.cta":"Zusammenführung starten","mrg.dev.cancel":"Zusammenführen abbrechen","mrg.dev.pending":"Zusammenführung wird gestartet…","mrg.cand.title":"„{name}“ in ein Gerät zusammenführen","mrg.cand.body":"PowerGuesser passt das gewählte Gerät mit den Läufen dieses Kandidaten neu an und prüft das Ergebnis auf zurückgehaltenen Tagen. Jetzt ändert sich nichts: Besteht die Neuanpassung die Prüfung, erscheint sie am Gerät als Aktualisierung, die sich annehmen oder verwerfen lässt. Dieser Kandidat ist in der Prüfung ausgeblendet, solange die Zusammenführung aussteht. Um Kandidaten miteinander zu kombinieren, stattdessen „Kandidaten zusammenführen…“ verwenden.","mrg.cand.field":"Gerät","mrg.cand.none":"Es ist kein bestätigtes geschaltetes Gerät verfügbar. Zuerst einen Kandidaten als Gerät bestätigen.","mrg.cand.none_selected":"Ein Gerät auswählen.","mrg.cand.cta":"Zusammenführung starten","mrg.cand.cancel":"Zusammenführen abbrechen","mrg.cand.pending":"Zusammenführung wird gestartet…","mrg.open_device":"Gerät öffnen","toast.mrg_started":"Zusammenführung gestartet. „{name}“ ist in der Prüfung ausgeblendet, bis das Ergebnis vorliegt.","toast.mrg_started_device":"Zusammenführung von „{name}“ in „{device}“ gestartet. Den Vorschlag auf der Geräteseite prüfen.","banner.mrg_start_stale":"Ein Kandidat oder dieses Gerät hat sich geändert, während die Auswahl geöffnet war. Neu laden und erneut versuchen.","mrg.review_note.one":"1 Kandidat ist ausgeblendet, solange seine Zusammenführung in ein Gerät aussteht. Er erscheint hier wieder, wenn sie nicht übernommen wird.","mrg.review_note.other":"{n} Kandidaten sind ausgeblendet, solange ihre Zusammenführung in ein Gerät aussteht. Sie erscheinen hier wieder, wenn sie nicht übernommen wird.","mrg.pend.heading":"Zusammenführung läuft","mrg.pend.body":"PowerGuesser passt dieses Gerät mit den Läufen der unten genannten Kandidaten neu an. Das kann einige Minuten dauern. Am Gerät hat sich nichts geändert. Besteht das Ergebnis die Prüfungen, erscheint es hier als Aktualisierung zum Annehmen.","mrg.pend.list_label":"Kandidaten dieser Zusammenführung","mrg.pend.outcome_hint":"Besteht eine Prüfung nicht, kehren die Kandidaten mit der Begründung in die Prüfung zurück.","prop.intro_merge":"Es wurde angefordert, Kandidaten in dieses Gerät zusammenzuführen. PowerGuesser hat es mit deren Läufen neu angepasst und schlägt das Ergebnis vor. Bis zur Annahme ändert sich nichts. Die Kandidaten bleiben bis dahin in der Prüfung ausgeblendet. Das Gerät behält seine Sensoren, Entitäts-IDs und den Energiezähler.","prop.score_note.merge_holdout":"Beide Versionen wurden auf denselben {days} zurückgehaltenen Tagen nachgespielt, die die Neuanpassung nie gesehen hat. Das ist eine Prüfung auf Verschlechterung, keine gemessene Genauigkeit.","prop.mrg.heading":"Was diese Zusammenführung ändert","prop.mrg.runs.one":"1 Lauf","prop.mrg.runs.other":"{n} Läufe","prop.mrg.range":"{first} bis {last}","prop.mrg.dup":"Bereits gezählt","prop.mrg.kept":"Aktuelle Läufe weiterhin zugeordnet","prop.mrg.kept_value":"{x} von {y}","prop.mrg.cutoff":"Angepasst auf Daten vor","prop.mrg.cutoff_note":"Die letzten {days} Tage wurden zurückgehalten und nie für die Anpassung verwendet.","prop.mrg.checks":"Diese Aktualisierung wurde nur vorgeschlagen, weil sie die Qualitätsprüfung, den Vergleich mit der aktuellen Version auf denselben Tagen und die Prüfung bestanden hat, dass die aktuellen Läufe des Geräts weiterhin zugeordnet werden.","prop.mrg.plug_notice":"Die Steckdosen-Verknüpfung kann durch diese Zusammenführung entfallen oder sich ändern. Mit dem Annehmen endet die laufende Steckdosen-Validierungssitzung, wie bei jeder neuen Version. Danach die Verknüpfung prüfen.","prop.mrg.multimodal_notice":"Die hinzugefügten Läufe sehen nach zwei verschiedenen Betriebsarten aus. Das Zusammenführen kann das Modell dieses Geräts verwischen. Vor dem Annehmen die Score-Änderung prüfen.","prop.mrg.undo_hint":"Nach dem Annehmen lässt sich diese Zusammenführung auf dieser Seite rückgängig machen, solange keine neuere Version aktiv ist. Die Kandidaten kehren dann in die Prüfung zurück.","prop.mrg.discard_hint":"Beim Verwerfen kehren die Kandidaten mit der Begründung in die Prüfung zurück. Das Gerät bleibt unverändert.","toast.mrg_accepted":"Zusammenführung für „{name}“ angenommen.","toast.mrg_discarded":"Zusammenführung für „{name}“ verworfen. Die Kandidaten sind wieder in der Prüfung.","mrg.undo.heading":"Letzte Zusammenführung","mrg.undo.body":"Zusammengeführt am {when}:","mrg.undo.body_nonames":"Zusammengeführt am {when}.","mrg.undo.list_label":"Zusammengeführte Kandidaten","mrg.undo.hint":"Das Rückgängigmachen stellt die Version vor der Zusammenführung wieder her, entfernt die zusammengeführten Namen von diesem Gerät und bringt die Kandidaten in die Prüfung zurück. Sensoren, Entitäts-IDs und der Energiezähler bleiben erhalten.","mrg.undo.open":"Zusammenführung rückgängig machen…","mrg.undo.blocked":"Es gibt neuere Versionen; diese zuerst zurücksetzen, dann die Zusammenführung rückgängig machen.","mrg.undo.title":"Die Zusammenführung in „{name}“ rückgängig machen?","mrg.undo.dialog_body":"Dadurch wird die Parameterversion vor der Zusammenführung wiederhergestellt und die zusammengeführten Namen werden von diesem Gerät entfernt. Die Kandidaten kehren in die Prüfung zurück. Nichts wird gelöscht: Versionen, Sensoren, Entitäts-IDs, der Energiezähler und die Läufe der Kandidaten bleiben erhalten. Eine spätere Zusammenführung braucht eine neue Neuanpassung und einen neuen Vorschlag.","mrg.undo.cta":"Zusammenführung rückgängig machen","mrg.undo.cancel":"Zusammenführung behalten","mrg.undo.pending":"Wird rückgängig gemacht…","toast.mrg_undone":"Zusammenführung für „{name}“ rückgängig gemacht. Die Kandidaten sind wieder in der Prüfung.","banner.mrg_undo_stale":"Diese Zusammenführung lässt sich nicht mehr rückgängig machen, weil sich das Gerät geändert hat. Gerät neu laden, um den aktuellen Stand zu sehen.","banner.mrg_undo_blocked":"Es gibt neuere Versionen; diese zuerst zurücksetzen, dann die Zusammenführung rückgängig machen.","mrg.out.title":"Zusammenführung in „{device}“ nicht übernommen","mrg.out.title_noname":"Zusammenführung nicht übernommen","mrg.out.scores":"Aktiv {current}, Neuanpassung {new}","mrg.out.reason.gate_failed":"Die Neuanpassung hat die Qualitätsprüfung nicht bestanden. Das Gerät wurde nicht verändert.","mrg.out.reason.ab_failed":"Auf denselben zurückgehaltenen Tagen war die Neuanpassung schlechter als die aktuelle Version. Das Gerät wurde nicht verändert.","mrg.out.reason.retention_failed":"Die Neuanpassung hätte zu viele der aktuellen Läufe des Geräts nicht mehr zugeordnet. Das Gerät wurde nicht verändert.","mrg.out.reason.refit_error":"Die Neuanpassung ist mit einem Fehler fehlgeschlagen. Das Gerät wurde nicht verändert. Später erneut versuchen; Details stehen im Home-Assistant-Protokoll.","mrg.out.reason.discarded":"Die vorgeschlagene Zusammenführung wurde verworfen. Das Gerät wurde nicht verändert.","mrg.out.reason.target_gone":"Das Zielgerät wurde stillgelegt, gelöscht oder ist nicht mehr bestätigt.","mrg.out.reason.run_dismissed":"Ein für diese Zusammenführung verwendeter Lauf wurde verworfen, daher wurde der Vorschlag zurückgezogen. Erneut zusammenführen, um ohne ihn neu anzupassen.","mrg.out.reason.undone":"Die Zusammenführung in dieses Gerät wurde rückgängig gemacht. Dieser Kandidat ist wieder in der Prüfung.","mrg.out.reason.insufficient_data":"Für die Prüfung der Neuanpassung lagen vor und während der zurückgehaltenen Tage nicht genug Daten vor. Das Gerät wurde nicht verändert. Erneut versuchen, wenn mehr Tage aufgezeichnet sind.","mrg.out.reason.unknown":"Zusammenführung nicht übernommen ({code}). Das Gerät wurde nicht verändert."};var ia={en:He,de:jr};function Be(a){if(!a)return"en";let r=a.toLowerCase();return r==="de"||r.startsWith("de-")||r.startsWith("de_")?"de":"en"}function aa(a,r){return r?a.replace(/\{(\w+)\}/g,(e,t)=>{let n=r[t];return n===void 0?e:String(n)}):a}function i(a,r,e){let n=ia[a][r]??He[r]??r;return aa(n,e)}function k(a,r,e,t){let n=new Intl.PluralRules(a).select(e),s=`${r}.${n}`,l=s in He?s:`${r}.other`;return i(a,l,{...t,n:e})}function Xr(a){try{return new URL(a,import.meta.url).searchParams.get("v")}catch{return null}}function Yr(a,r){return a.api_version!==r.apiVersion?!0:r.bundleHash&&a.bundle_hash?r.bundleHash!==a.bundle_hash:!1}function gt(a,r){let e=new Intl.DateTimeFormat("en-US",{timeZone:a,hourCycle:"h23",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"}).formatToParts(new Date(r)),t={};for(let l of e)l.type!=="literal"&&(t[l.type]=l.value);let n=Date.UTC(Number(t.year),Number(t.month)-1,Number(t.day),Number(t.hour),Number(t.minute),Number(t.second)),s=Math.floor(r/1e3)*1e3;return n-s}function mt(a,r){let e=new Intl.DateTimeFormat("en-US",{timeZone:r,hourCycle:"h23",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"}).formatToParts(new Date(a)),t={};for(let n of e)n.type!=="literal"&&(t[n.type]=n.value);return Date.UTC(Number(t.year),Number(t.month)-1,Number(t.day),Number(t.hour),Number(t.minute),Number(t.second))}var sa=/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:Z)?$/;function ft(a,r){let e=sa.exec(a.trim());if(e===null)return[];let[,t,n,s,l,d,p]=e,u=Date.UTC(Number(t),Number(n)-1,Number(s),Number(l),Number(d),Number(p??"0")),m=new Set([gt(r,u-432e5),gt(r,u+432e5),gt(r,u)]),v=[];for(let w of m){let x=u-w;mt(x,r)===u&&!v.includes(x)&&v.push(x)}return v.sort((w,x)=>w-x)}function oa(a,r){let e=ft(a,r);return e.length===1?{kind:"ok",ms:e[0]}:e.length>1?{kind:"ambiguous",ms:null}:{kind:"nonexistent",ms:null}}function la(a,r){let e=new Intl.DateTimeFormat("en-US",{timeZone:r,hourCycle:"h23",hour:"2-digit",minute:"2-digit"}).formatToParts(new Date(a)),t={};for(let n of e)n.type!=="literal"&&(t[n.type]=n.value);return{hour:Number(t.hour),minute:Number(t.minute)}}function Jr(a,r){let{hour:e,minute:t}=la(a,r);return e===0&&t===0}function ye(a,r){if(a==null||Number.isNaN(Number(a)))return null;let e={};for(let t of new Intl.DateTimeFormat("en-US",{timeZone:r,hourCycle:"h23",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"}).formatToParts(new Date(Number(a))))t.type!=="literal"&&(e[t.type]=t.value);return`${e.year}-${e.month}-${e.day}T${e.hour}:${e.minute}:${e.second}`}function xe(a,r,e,t){let n=Math.max(1,Math.round(t))*6e4,s=mt(a,e),l=mt(r,e),d=[],p=Math.ceil(s/n)*n;for(;p<=l;p+=n){let u=new Date(p),m=`${String(u.getUTCFullYear()).padStart(4,"0")}-${String(u.getUTCMonth()+1).padStart(2,"0")}-${String(u.getUTCDate()).padStart(2,"0")}T${String(u.getUTCHours()).padStart(2,"0")}:${String(u.getUTCMinutes()).padStart(2,"0")}`,v=oa(m,e);v.ms!==null&&d.push(v.ms)}return d}var we=[1,2,5,10,15,30,60,120,180,360],da=42;function vt(a,r){if(r<=0||a<=0)return we[we.length-1];for(let e of we)if(a*e*6e4/r>=da)return e;return we[we.length-1]}var ke=3e4,ca=8;function Se(a,r=ke){return Math.round(a/r)*r}function _t(a,r,e){let t=e.to-e.from;return r<=0?e.from:e.from+a/r*t}function de(a,r,e){let t=e.to-e.from;return t<=0?0:(a-e.from)/t*r}function Qr(a,r,e,t){if(Math.abs(r-a)<ca)return null;let n=Math.max(t.from,Math.min(t.to,Se(_t(a,e,t)))),s=Math.max(t.from,Math.min(t.to,Se(_t(r,e,t)))),l=Math.min(n,s),d=Math.max(n,s);return{start:{ms:l,typed:null},end:{ms:d,typed:null}}}function $e(a,r,e,t){let n=Se(e);if(r==="start"){let d=a.end.ms===null?t.to:a.end.ms-ke;return{start:{ms:Math.max(t.from,Math.min(n,d)),typed:null},end:a.end}}let s=a.start.ms===null?t.from:a.start.ms+ke,l=Math.min(t.to,Math.max(n,s));return{start:a.start,end:{ms:l,typed:null}}}function en(a,r,e,t,n){return $e(a,r,_t(e,t,n),n)}function tn(a,r,e){if(a===null||a.start.ms===null||a.end.ms===null)return null;let t=de(a.start.ms,r,e),n=de(a.end.ms,r,e);return{x:Math.min(t,n),w:Math.abs(n-t),startX:t,endX:n}}function rn(a,r,e,t,n){let s=e==="start"?t.start:t.end;if(s.ms===null)return t;let l=r?10*ke:ke;switch(a){case"ArrowLeft":return $e(t,e,s.ms-l,n);case"ArrowRight":return $e(t,e,s.ms+l,n);case"Home":return $e(t,e,n.from,n);case"End":return $e(t,e,n.to,n);default:return t}}function nn(a,r){let e=a.trim();if(e==="")return{ms:null,typed:""};let t=ft(e,r);if(t.length===0)return{ms:null,typed:e};if(t.length>1)return{ms:Se(t[0]),typed:e};let n=Se(t[0]);return{ms:n,typed:ye(n,r)??e}}function Ee(a){return a.typed!==null?a.typed:a.ms===null?"":new Date(a.ms).toISOString()}function an(a){return a.start.ms===null||a.end.ms===null?null:a.end.ms-a.start.ms}function sn(a,r){let e=a.start.ms,t=a.end.ms;if(e===null||t===null)return null;let n=r.to-r.from;return e<r.from?e+n:t>r.to?t:null}function on(a){return a.callWS({type:"powerguesser/info"})}function ln(a,r,e){return a.callWS({type:"powerguesser/compare",a:r,b:e})}function dn(a){return a.callWS({type:"powerguesser/devices/list"})}function cn(a,r){return a.callWS({type:"powerguesser/devices/detail",uuid:r})}function pn(a,r,e){return a.callWS({type:"powerguesser/devices/proposal/accept",uuid:r,expect:e})}function un(a,r,e){return a.callWS({type:"powerguesser/devices/proposal/discard",uuid:r,expect:e})}function bt(a,r,e,t){return a.callWS({type:"powerguesser/devices/merge/start",uuid:r,expect_v:e,sources:t.map(n=>({signature_id:n.signature_id,expect:n.expect}))})}function hn(a,r,e){return a.callWS({type:"powerguesser/devices/merge/undo",uuid:r,expect_v:e})}function gn(a){return a.callWS({type:"powerguesser/devices/report"})}function mn(a,r,e){return a.callWS({type:"powerguesser/traces",target:r,starts:[...e]})}var pa=["conflict","name_invalid","preview_needs_runs","invalid_request","not_loaded","unauthorized","plug_confirm_required"];function fn(a){return a.callWS({type:"powerguesser/review/list"})}function vn(a,r){return a.callWS({type:"powerguesser/review/candidate",signature_id:r})}function _n(a,r,e,t){return a.callWS({type:"powerguesser/review/confirm",signature_id:r.signature_id,expect:r.expect,name:e,override:t})}function bn(a,r,e){return a.callWS({type:"powerguesser/review/rename",signature_id:r.signature_id,expect:r.expect,name:e})}function wn(a,r){return a.callWS({type:"powerguesser/review/dismiss",signature_id:r.signature_id,expect:r.expect})}function wt(a,r,e,t){return a.callWS({type:"powerguesser/occurrence/dismiss",target_kind:r.kind,target_id:r.id,start_ms:e,confirm_plug_run:t})}function yt(a,r){return a.callWS({type:"powerguesser/occurrence/restore",tombstone_id:r})}function yn(a,r,e){return a.callWS({type:"powerguesser/review/merge",signature_id:r.signature_id,expect:r.expect,sources:e.map(t=>({signature_id:t.signature_id,expect:t.expect}))})}function P(a){if(a&&typeof a=="object"){let r=a.code;if(typeof r=="string"&&r)return r;let e=a.error;if(e&&typeof e.code=="string"&&e.code)return e.code}return"unknown"}function V(a){let r=P(a);return pa.includes(r)?r:"unknown"}function xn(a){return a.callWS({type:"powerguesser/capture/state"})}function $n(a,r,e){return a.callWS({type:"powerguesser/capture/start",target_type:r,target:e})}function kn(a,r){let e={type:"powerguesser/capture/stop"};return r!==void 0&&(e.capture_id=r),a.callWS(e)}function Sn(a,r){let e={type:"powerguesser/capture/cancel"};return r!==void 0&&(e.capture_id=r),a.callWS(e)}function En(a,r){return a.callWS({type:"powerguesser/capture/trace",capture_id:r})}function Cn(a,r){return a.callWS({type:"powerguesser/capture/delete",capture_id:r})}function Dn(a,r,e,t){return a.callWS({type:"powerguesser/capture/reassign",capture_id:r,target_type:e,target:t})}function Ln(a,r,e){let t={type:"powerguesser/capture/residual",range_s:r};return e!==void 0&&(t.end_ms=e),a.callWS(t)}function Rn(a,r,e,t){return a.callWS({type:"powerguesser/capture/preview",start:Ee(r.start),end:Ee(r.end),target_type:e,target:t})}function Tn(a,r,e,t,n){return a.callWS({type:"powerguesser/capture/create",start:Ee(r.start),end:Ee(r.end),target_type:e,target:t,expect_rise_ms:n.rise_ms,expect_fall_ms:n.fall_ms})}function te(a){let r=Math.floor(a);return a-r===.5?r%2===0?r:r+1:Math.round(a)}function ua(a){return a==="de"?",":"."}function ha(a,r,e){return r.toFixed(e).replace(".",ua(a))}function z(a){if(a==null)return null;let r=Number(a);if(r<60)return"<1 min";let e=te(r/60);if(e<60)return`${e} min`;let t=Math.floor(e/60),n=e-t*60;return`${t} h ${n} min`}function H(a,r){if(r==null)return null;let e=te(Number(r));return e>=1e3?`${ha(a,e/1e3,2)} kWh`:`${e} Wh`}function De(a){if(a==null)return null;let r=Number(a),e=te(r/60);if(e<60)return`${e} min`;let t=te(r/3600);if(t<48)return`${t} h`;let n=Math.floor(t/24),s=t-n*24;return`${n} d ${s} h`}function ce(a){if(a==null)return null;let r=Number(a);if(Number.isNaN(r))return null;let t=(Math.trunc(r)%1440+1440)%1440,n=String(Math.floor(t/60)).padStart(2,"0"),s=String(t%60).padStart(2,"0");return`${n}:${s}`}function S(a,r,e){if(a==null||Number.isNaN(Number(a)))return null;let t=new Intl.DateTimeFormat(e,{timeZone:r,weekday:"short",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(new Date(Number(a))),n={};for(let s of t)s.type!=="literal"&&(n[s.type]=s.value);return`${n.weekday} ${n.year}-${n.month}-${n.day} ${n.hour}:${n.minute}`}function Le(a,r){if(a==null||Number.isNaN(Number(a)))return null;let e=Ce(new Intl.DateTimeFormat("en",{timeZone:r,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date(Number(a))));return`${e.year}-${e.month}-${e.day}`}function F(a,r,e,t){if(a==null||r===null||r===void 0||Number.isNaN(Number(a))||Number.isNaN(Number(r)))return null;let n=new Intl.DateTimeFormat(t,{timeZone:e,weekday:"short",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}),s=Ce(n.formatToParts(new Date(Number(a)))),l=Ce(n.formatToParts(new Date(Number(r)))),d=`${s.year}-${s.month}-${s.day}`,p=`${l.year}-${l.month}-${l.day}`,u=s.weekday.replace(/\.$/,"");return d===p?`${u} ${d} ${s.hour}:${s.minute} – ${l.hour}:${l.minute}`:`${d} ${s.hour}:${s.minute} – ${p} ${l.hour}:${l.minute}`}function Ce(a){let r={};for(let e of a)e.type!=="literal"&&(r[e.type]=e.value);return r}function re(a,r){return r==null?null:new Intl.NumberFormat(a,{minimumFractionDigits:1,maximumFractionDigits:1,useGrouping:!1}).format(Number(r)*100)}function E(a,r,e){return r==null?null:new Intl.NumberFormat(a,{minimumFractionDigits:e,maximumFractionDigits:e,useGrouping:!1}).format(Number(r))}function N(a){return a==null?null:`+${te(Number(a))} W`}function Ue(a,r,e){if(r==null)return null;let t=Number(r);if(Number.isNaN(t))return null;let n=Math.abs(t),s=e(n);return s===null?null:t===0||s===e(0)?s:`${t<0?"−":"+"}${s}`}function Z(a,r){let e=new Intl.DateTimeFormat(a,{weekday:"short",timeZone:"UTC"});return r.map(t=>e.format(new Date(Date.UTC(2024,0,1+(Number(t)||0))))).join(", ")}function M(a,r){if(a==null||Number.isNaN(Number(a)))return null;let e=Ce(new Intl.DateTimeFormat("en",{timeZone:r,hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"}).formatToParts(new Date(Number(a))));return`${e.hour}:${e.minute}:${e.second}`}function Ve(a,r,e){if(a==null||Number.isNaN(Number(a)))return null;let t=Ce(new Intl.DateTimeFormat(e,{timeZone:r,weekday:"short",month:"2-digit",day:"2-digit"}).formatToParts(new Date(Number(a))));return`${t.weekday.replace(/\.$/,"")} ${t.month}-${t.day}`}function Oe(a){switch(a){case"invalid_name":return"cap.err.name";case"target_unknown":case"target_ambiguous":return"cap.err.target";case"store_full":return"cap.err.store_full";case"already_open":return"cap.live.busy_elsewhere";case"invalid_window":return"cap.err.invalid_window";case"future_end":return"cap.err.future_end";case"window_too_long":return"cap.err.window_too_long";case"too_short_for_rate":return"cap.err.too_short_for_rate";case"interval_too_coarse":return"cap.err.interval_too_coarse";case"outside_buffer":return"cap.err.outside_buffer";case"across_gap":return"cap.err.across_gap";case"ambiguous_local_time":return"cap.err.ambiguous_local_time";case"nonexistent_local_time":return"cap.err.nonexistent_local_time";default:return null}}function Pn(a){switch(a){case"no_off_edge":return"cap.live.failed.no_off_edge";case"no_edge_pair":return"cap.live.failed.no_edge_pair";case"timeout":return"cap.live.failed.timeout";case"restart":return"cap.live.failed.restart";case"metered_or_flat":return"cap.live.failed.metered_or_flat";default:return"cap.live.failed.generic"}}function Mn(a,r){return a===null?!1:a.kind==="new_device"?r.trim().length>0:!0}function An(a,r,e){return a==="resolving"&&r&&e}function xt(a,r){let e=a===null?"none":`${a.start.ms??"?"}>${a.start.typed??""}`,t=a===null?"none":`${a.end.ms??"?"}>${a.end.typed??""}`,n=r===null?"none":r.kind==="new_device"?`new:${r.name}`:`${r.kind}:${r.id}`;return`${e}~${t}~${n}`}function zn(a,r){return a!==null&&a!==r}function qn(a,r,e){return e?a===null?"cap.target.hint":r===null||r.start.ms===null||r.end.ms===null?"win.status_none":null:"banner.offline"}function Nn(a,r,e,t,n,s){return!(!t||e||r||a===null||a==="none"||n===null||n.kind==="new_device"&&s.trim().length===0)}function Kn(a,r){if(r!=null)return V(r)==="conflict"?{kind:"conflict"}:{kind:"error",key:"error.generic",params:{code:P(r)}};if(a===null)return{kind:"error",key:"error.generic",params:{code:"unknown"}};if(a.ok)return{kind:"saved",capture:a.capture};let e=a.refused;if(e.code==="resnap"&&a.preview)return{kind:"resnap",preview:a.preview};let t=Oe(e.code);return t!==null?{kind:"error",key:t,params:e.details}:{kind:"error",key:"error.generic",params:{code:e.code}}}function Hn(a,r,e){let t=["review","capture","devices"],n=t.length-1;if(r==="Home")return t[0];if(r==="End")return t[n];let s=t.indexOf(a);return r==="ArrowRight"?t[(s+(e?-1:1)+t.length)%t.length]:r==="ArrowLeft"?t[(s+(e?1:-1)+t.length)%t.length]:a}function Bn(a,r){return a===!0||r==="always_hidden"}function Ie(a){let{rows:r,loading:e,error:t}=a;return t==="unauthorized"?{kind:"forbidden",busy:!1,rows:r??[]}:t==="not_loaded"?{kind:"not_loaded",busy:!1,rows:r??[]}:r===null?e?{kind:"loading",busy:!0,rows:[]}:t?{kind:"error",busy:!1,rows:[]}:{kind:"loading",busy:!0,rows:[]}:{kind:r.length===0?"empty":"populated",busy:e,rows:r}}function $t(a,r){return r&&a.length>0?a[0]:null}function Un(a){return a==="conflict"?{banner:"conflict"}:{error:{key:"error.generic",code:a}}}function kt(a,r,e){return a!==null&&r.includes(a)?{select:a,backToList:!1}:e?{select:r.length>0?r[0]:null,backToList:!1}:{select:null,backToList:!0}}function Vn(a){if(a===null)return{close:!0,refetch:!0};switch(a){case"conflict":return{close:!0,banner:"conflict"};case"name_invalid":return{close:!1,field:"name.invalid"};case"preview_needs_runs":return{close:!1,showGate:!0};case"not_loaded":return{close:!1,alert:"error.not_loaded"};case"unauthorized":return{close:!1,alert:"forbidden.heading"};default:return{close:!1,alert:"error.generic",code:a}}}function On(a,r){return`${a}.${r?"pending":"cta"}`}function St(a,r){return!a}function Ge(a){return a.trim().length===0}function In(a){return a==null?{tooFew:!0}:{tooFew:!1,tod:a.tod===null||a.tod===void 0?"rhythm.tod_none":"rhythm.tod_range",weekdays:a.weekdays.length===0?"rhythm.weekdays_flat":"rhythm.weekdays_top"}}function Gn(a){return a>1}function Wn(a,r,e){let t=new Set(r);return a.filter(n=>t.has(n.signature_id)&&n.signature_id!==e).map(n=>({signature_id:n.signature_id,expect:n.expect}))}function Fn(a,r,e){return[...a,...r].filter(t=>!(t.kind===e.kind&&t.id===e.id))}function Zn(a){return a!==null}var jn="cancel";function Xn(a){let r=[];return a.reloadRequired&&r.push("reload_required"),a.offline&&r.push("offline"),a.conflict&&r.push("conflict"),a.actionError&&r.push("action_error"),r}function Re(a){return!a.connected||a.pending}function Yn(a){return a?"action_error_banner":"list_error"}function Et(a){switch(a){case"confirm":return"toast.confirmed";case"rename":return"toast.renamed";case"merge":return"toast.merged";case"dismiss":return"toast.dismissed";case"capdel":return"toast.capture_deleted";case"capre":return"toast.capture_reassigned";case"mrgundo":return"toast.mrg_undone"}}var Jn="cancel";function ga(a,r,e){if(e.length===0)return null;if(e.includes(r))return r;let t=a.indexOf(r);if(t<0)return e[0];let n=Math.min(t,e.length-1);return e[t]??e[n]??null}function Qn(a,r){let e=ga(r.previousIds,r.removedId,r.currentIds);return a==="rename"&&e===r.removedId?{select:e,backToList:!1,focus:"rename"}:r.wide?{select:e,backToList:!1,focus:e===null?"heading":"row"}:{select:e,backToList:!0,focus:e===null?"heading":"row"}}function ei(a,r){let e=a.indexOf(r);if(e<0||a.length<=1)return{kind:"heading"};let t=a[e+1]??a[e-1];return t===void 0?{kind:"heading"}:{kind:"item",key:t}}function ti(a){return a?"toast.occ_dismissed_low":"toast.occ_dismissed"}function We(a,r){return(a??null)!==(r??null)}function ri(a){switch(a.state){case"here":return"occ.from_here";case"other":return"occ.from_other";case"gone":return"occ.from_gone";default:return"occ.from_gone"}}function ni(a,r,e){let t=a.indexOf(r),n=t>=0?a[t+1]:void 0;return n!==void 0&&n!==r?{kind:"item",key:n}:e?{kind:"disclosure"}:{kind:"heading"}}var q={left:44,right:12,top:12,bottom:28},Ct=96;function oi(a,r){let e=Math.max(1,r-q.left-q.right);if(a==="tile")return{w:Math.max(1,r),h:Ct};let t=r>=540?200-q.top-q.bottom:176-q.top-q.bottom;return{w:e,h:t}}function j(a){if(!(a>0))return 1;let r=Math.pow(10,Math.floor(Math.log10(a)));for(let e of[1,2,2.5,5,10])if(a<=e*r)return e*r;return 10*r}function ie(a,r,e=0){let t=[];for(let n=0;n<=r;n+=1)t.push(e+(a-e)*n/r);return t}function li(a,r){let e=j(r);return{lo:a<0?-j(-a):0,hi:e}}var ma={s:[5,10,15,30,60,120,300,600],min:[60,120,300,600,900,1800],h:[1800,3600,5400,7200,10800,21600,43200,86400,172800]};function Fe(a,r){let e=Math.max(1,a),t=e<6e5?"s":e<108e5?"min":"h",n=r>=540?7:5,s=ma[t],l=s[s.length-1];for(let p of s)if(Math.floor(e/(p*1e3))+1<=n){l=p;break}let d=[];for(let p=0;p<=e;p+=l*1e3)d.push(p);return{unit:t,ticks:d}}var fa={s:1e3,min:6e4,h:36e5};function Ze(a,r,e){let t=a/fa[r];return E(e,t,Number.isInteger(t)?0:1)??""}function Te(a){let r=a.step_ms,e=[];if(a.k<=1){for(let n=0;n<a.w.length;n+=1)e.push({t:n*r,w:a.w[n]});return e}let t=a.k*r;for(let n=0;n*2<a.w.length;n+=1)e.push({t:(n+.25)*t,w:a.w[2*n]}),e.push({t:(n+.75)*t,w:a.w[2*n+1]});return e}function pe(a){return(Math.round(a*100)/100).toString()}function ae(a){let r="",e=!1;for(let t of a){if(t===null){e=!1;continue}r+=`${e?"L":"M"}${pe(t.x)} ${pe(t.y)} `,e=!0}return r.trim()}function je(a,r,e){let t=[];if(r<=0||e<=0)return t;let n=d=>d/r*e,s=null,l=!1;for(let d of a){if(d.w===null){l=!0;continue}if(l&&s!==null){let p=n(s),u=n(d.t)-p;u>4&&t.push({x:p,w:u})}l=!1,s=d.t}return t}function di(a,r){return Math.max(0,Math.min(8,a-r))}function ci(a,r){return a.slice(r,r+8)}function Dt(a,r){let e=new Set(r);return a.filter(t=>e.has(t))}function Lt(a,r){return a.k<=1?r*a.step_ms:(Math.floor(r/2)+(r%2===1?.75:.25))*a.k*a.step_ms}function pi(a,r){return a.k<=1?r*a.step_ms:(r+.5)*a.k*a.step_ms}function ui(a,r,e,t){let n=Math.min(a.length,r.length),s="",l=[],d=[],p=()=>{if(l.length>=2){let u=[...d].reverse();s+=`M${l.join(" L ")} L${u.join(" L ")} Z `}l=[],d=[]};for(let u=0;u<n;u+=1){let m=a[u],v=r[u];if(m===null||v===null){p();continue}l.push(`${pe(e(u))} ${pe(t(v))}`),d.push(`${pe(e(u))} ${pe(t(m))}`)}return p(),s.trim()}function Rt(a){if(a===null)return null;let r=null;for(let e of a)e!==null&&(r=r===null?e:Math.max(r,e));return r}function Tt(a){let r=0;for(let e=0;e<a.median.length;e+=1)a.median[e]!==null&&(r=e);return Lt(a,r)}var ne={left:44,right:12,top:24,bottom:28},ii={wide:160,narrow:144};function hi(a){let r=Math.max(1,a-ne.left-ne.right),e=a>=540?ii.wide:ii.narrow;return{w:r,h:Math.max(1,e-ne.top-ne.bottom)}}function Xe(a){let r=a.step_ms,e=[];if(a.k<=1){for(let n=0;n<a.w.length;n+=1)e.push({t:a.start_ms+n*r,w:a.w[n]});return e}let t=a.k*r;for(let n=0;n*2<a.w.length;n+=1)e.push({t:a.start_ms+(n+.25)*t,w:a.w[2*n]}),e.push({t:a.start_ms+(n+.75)*t,w:a.w[2*n+1]});return e}function Ye(a,r,e,t){let n=e-r;return n<=0?0:(a-r)/n*t}var O={left:44,right:12,top:12,bottom:40},ai={wide:240,narrow:200};function Pt(a){let r=Math.max(1,a-O.left-O.right),e=a>=540?ai.wide:ai.narrow;return{w:r,h:Math.max(1,e-O.top-O.bottom)}}var gi=21600;function Pe(a){return a===3600||a===21600}function mi(a,r){return Math.hypot(a,r)<8}function fi(a,r,e){let n=(r??-1/0)+216e5;return Math.min(Math.max(a+108e5,n),e)}function Mt(a,r){return r!==null&&a>r}function vi(a,r){return a<r}function va(a,r){let e=r>=484;switch(a){case 3600:return e?10:20;case 21600:return e?60:120;case 86400:return e?180:360;case 604800:return e?1440:2880;default:return e?60:120}}var si={clock:34,day:58};function _a(a,r,e,t){if(a.length<2||r<=0)return[...a];let n=1/0;for(let s=1;s<a.length;s+=1)n=Math.min(n,e*(a[s]-a[s-1])/r);return n>=t+8?[...a]:a.filter((s,l)=>l%2===0)}function _i(a,r,e,t){let n=Math.max(1,r*1e3),s=va(r,e),l=xe(a-n,a,t,s),d=r===604800?si.day:si.clock;return _a(l,n,e,d)}function bi(a,r,e,t){if(a.length===0)return[];let n=a.map((s,l)=>l===0||Jr(s,r));return a.length>=2&&n[0]&&n[1]&&e>0&&t*(a[1]-a[0])/e<66&&(n[0]=!1),n}var h={hass:null,traces:new Map,devices:{rows:null,loading:!1,error:null},capture:{target:null,newName:"",preview:null,previewKey:null,previewLoading:!1,previewError:null,creating:!1,createError:null,saved:null,resnap:!1},residual:{rangeS:gi,endMs:null,answer:null},draft:null};function wi(a,r){return`${a}:${r}`}function ba(){return{status:"idle",starts:[],runs:new Map,view:"multiples",collapsed:!1,failedKind:null}}function yi(a,r){return h.traces.get(wi(a,r))??ba()}function I(a,r,e){h.traces.set(wi(a,r),e)}var wa={"information-outline":"M11,9H13V7H11M12,20C7.59,20 4,16.41 4,12C4,7.59 7.59,4 12,4C16.41,4 20,7.59 20,12C20,16.41 16.41,20 12,20M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M11,17H13V11H11V17Z","alert-circle-outline":"M11,15H13V17H11V15M11,7H13V13H11V7M12,2C6.47,2 2,6.5 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4A8,8 0 0,1 20,12A8,8 0 0,1 12,20Z",menu:"M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z","arrow-left":"M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",refresh:"M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z","chevron-left":"M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z","chevron-right":"M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z","chevron-down":"M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z","chevron-up":"M7.41,15.41L12,10.83L16.59,15.41L18,14L12,8L6,14L7.41,15.41Z"},At=class extends f{static{this.properties={icon:{type:String}}}static{this.styles=g`
    :host {
      display: inline-flex;
      width: 24px;
      height: 24px;
      color: currentColor;
    }

    svg {
      width: 100%;
      height: 100%;
      fill: currentColor;
    }
  `}render(){let r=this.icon?wa[this.icon]:void 0;return r?o`<svg viewBox="0 0 24 24" aria-hidden="true"><path d=${r}></path></svg>`:c}};customElements.get("pg-icon")||customElements.define("pg-icon",At);var zt=class extends f{static{this.properties={variant:{type:String,reflect:!0},text:{type:String},actionLabel:{type:String}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .banner {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        padding: 16px;
        border-radius: 8px;
        background: var(--pg-info-bg);
        border-inline-start: 4px solid var(--pg-accent);
        color: var(--pg-text);
        font-size: 14px;
        font-weight: 400;
        line-height: 1.5;
      }

      :host([variant="danger"]) .banner {
        background: var(--pg-danger-bg);
        border-inline-start-color: var(--pg-danger);
      }

      .banner pg-icon {
        width: 20px;
        height: 20px;
        flex: 0 0 auto;
        color: var(--pg-accent);
      }

      :host([variant="danger"]) .banner pg-icon {
        color: var(--pg-danger);
      }

      .text {
        flex: 1 1 auto;
      }

      .action {
        min-height: 44px;
        padding: 0 16px;
        border: 0;
        border-radius: 8px;
        background: transparent;
        color: var(--pg-accent);
        font: inherit;
        font-weight: 500;
        cursor: pointer;
        transition: background-color 120ms;
      }

      /* The danger banner's action carries the danger colour (like its icon), so
         it meets the UI-SPEC "danger on danger-bg" minimum (4.5) under every HA
         primary; accent-on-danger-bg does not (4.28 at #ff9800). */
      :host([variant="danger"]) .action {
        color: var(--pg-danger);
      }

      .action:hover {
        background: var(--pg-hover);
      }

      @media (prefers-reduced-motion: reduce) {
        .action {
          transition: none;
        }
      }
    `]}_onAction(){this.dispatchEvent(new CustomEvent("pg-action",{bubbles:!0,composed:!0}))}render(){let r=this.variant==="danger";return o`
      <div class="banner" role=${r?"alert":"status"}>
        <pg-icon
          icon=${r?"alert-circle-outline":"information-outline"}
        ></pg-icon>
        <span class="text">${this.text}</span>
        ${this.actionLabel?o`<button class="action" type="button" @click=${this._onAction}>
              ${this.actionLabel}
            </button>`:c}
      </div>
    `}};customElements.get("pg-banner")||customElements.define("pg-banner",zt);var qt=class extends f{static{this.properties={variant:{type:String},label:{type:String},ariaLabel:{attribute:"aria-label",type:String},icon:{type:String},disabled:{type:Boolean},type:{type:String},focusMode:{type:String,attribute:"focus",reflect:!0},ariaExpandedState:{type:String,attribute:"aria-expanded"},ariaControlsId:{type:String,attribute:"aria-controls"},description:{type:String}}}static{this.styles=[_,g`
      :host {
        display: inline-block;
      }

      .btn {
        box-sizing: border-box;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 8px;
        min-height: 44px;
        padding-inline: 16px;
        border: 1px solid transparent;
        border-radius: 8px;
        background: transparent;
        color: var(--pg-text);
        font-family: inherit;
        font-size: 14px;
        font-weight: 500;
        line-height: 1.5;
        text-align: center;
        cursor: pointer;
        transition: background-color 120ms;
      }

      .text {
        white-space: normal;
      }

      .btn pg-icon {
        width: 20px;
        height: 20px;
        flex: 0 0 auto;
      }

      .btn.filled {
        background: var(--pg-accent);
        color: var(--pg-on-accent);
      }

      .btn.filled-danger {
        background: var(--pg-danger);
        color: var(--pg-on-danger);
      }

      .btn.outlined {
        border-color: var(--pg-control-border);
        color: var(--pg-text);
      }

      .btn.text {
        color: var(--pg-accent);
      }

      .btn.icon {
        width: 44px;
        padding-inline: 0;
        color: var(--pg-text);
      }

      .btn.icon pg-icon {
        width: 24px;
        height: 24px;
      }

      /* focus="inset" draws the same 2 px focus ring inside the button (UI-SPEC
         Component Inventory): the ring belongs to the inner .btn in the shadow
         DOM, so a full-width footer button's ring is never clipped by its tile or
         row. The selector matches the host attribute set by the consumer. */
      :host([focus="inset"]) .btn:focus-visible {
        outline-offset: -4px;
      }

      /* The disabled fill beats these on specificity, so exclude it here too, as
         the filled rules below already do (review !24). */
      .btn.outlined:hover:not([aria-disabled="true"]),
      .btn.text:hover:not([aria-disabled="true"]),
      .btn.icon:hover:not([aria-disabled="true"]) {
        background: var(--pg-hover);
      }

      .btn.filled:hover:not([aria-disabled="true"]) {
        background: color-mix(in srgb, var(--pg-text) 8%, var(--pg-accent));
      }

      .btn.filled-danger:hover:not([aria-disabled="true"]) {
        background: color-mix(in srgb, var(--pg-text) 8%, var(--pg-danger));
      }

      .btn[aria-disabled="true"] {
        background: var(--pg-chip);
        color: var(--pg-text-2);
        border-color: transparent;
        cursor: not-allowed;
      }

      .description {
        margin: 4px 0 0;
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }

      @media (prefers-reduced-motion: reduce) {
        .btn {
          transition: none;
        }
      }
    `]}_onClick(r){this.disabled&&(r.stopImmediatePropagation(),r.preventDefault())}_hasDescription(){return this.description!==void 0&&this.description!==""}render(){let r=this.variant??"text",e="pg-button-description";return o`
      <button
        class="btn ${r}"
        type=${this.type??"button"}
        aria-label=${this.ariaLabel||c}
        aria-disabled=${this.disabled?"true":c}
        aria-expanded=${this.ariaExpandedState||c}
        aria-controls=${this.ariaControlsId||c}
        aria-describedby=${this._hasDescription()?e:c}
        @click=${this._onClick}
      >
        ${this.icon?o`<pg-icon icon=${this.icon}></pg-icon>`:c}
        ${this.label?o`<span class="text">${this.label}</span>`:c}
        <slot></slot>
      </button>
      ${this._hasDescription()?o`<p class="description pg-label" id=${e}>${this.description}</p>`:c}
    `}};customElements.get("pg-button")||customElements.define("pg-button",qt);var Nt=class extends f{static{this.properties={hass:{attribute:!1},narrow:{type:Boolean},showBack:{type:Boolean},refreshLabel:{type:String},backLabel:{type:String}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .toolbar {
        box-sizing: border-box;
        height: 56px;
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 0 8px;
        background: var(--pg-bg);
        border-bottom: 1px solid var(--pg-divider);
      }

      .leading,
      .trailing {
        flex: 0 0 auto;
        width: 44px;
        display: flex;
        align-items: center;
      }

      .trailing {
        justify-content: flex-end;
      }

      .title {
        flex: 1 1 auto;
        margin: 0;
        min-width: 0;
        font-size: 20px;
        font-weight: 500;
        line-height: 1.2;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
      }
    `]}_onMenu(){this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:!0,composed:!0}))}_onRefresh(){this.dispatchEvent(new CustomEvent("pg-refresh",{bubbles:!0,composed:!0}))}_onBack(){this.dispatchEvent(new CustomEvent("pg-back",{bubbles:!0,composed:!0}))}render(){let r=Be(this.hass?.language),e=Bn(this.narrow,this.hass?.dockedSidebar);return o`
      <header class="toolbar">
        <div class="leading">
          ${this.showBack?o`<pg-button
                variant="icon"
                icon="arrow-left"
                .ariaLabel=${this.backLabel||i(r,"nav.back")}
                @click=${this._onBack}
              ></pg-button>`:e?o`<pg-button
                  variant="icon"
                  icon="menu"
                  .ariaLabel=${i(r,"nav.menu")}
                  @click=${this._onMenu}
                ></pg-button>`:c}
        </div>
        <h1 class="title">${i(r,"app.title")}</h1>
        <div class="trailing">
          <pg-button
            variant="icon"
            icon="refresh"
            .ariaLabel=${this.refreshLabel||i(r,"nav.refresh")}
            @click=${this._onRefresh}
          ></pg-button>
        </div>
      </header>
    `}};customElements.get("pg-toolbar")||customElements.define("pg-toolbar",Nt);var Kt=class extends f{constructor(){super(...arguments);this._focusActiveOnUpdate=!1}static{this.properties={lang:{type:String},ids:{attribute:!1},active:{type:String},rtl:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
        background: var(--pg-bg);
        border-bottom: 1px solid var(--pg-divider);
      }

      .strip {
        box-sizing: border-box;
        display: flex;
        align-items: stretch;
        min-height: 48px;
        margin: 0 auto;
        max-width: 1200px;
      }

      @container (min-width: 600px) {
        .strip {
          padding: 0 24px;
        }
      }

      .tab {
        position: relative;
        box-sizing: border-box;
        display: flex;
        align-items: center;
        justify-content: center;
        min-height: 48px;
        padding: 0 16px;
        flex: 1 1 0;
        border: 0;
        background: transparent;
        color: var(--pg-text-2);
        font-family: inherit;
        font-size: 14px;
        font-weight: 500;
        line-height: 1.5;
        text-align: center;
        cursor: pointer;
      }

      @container (min-width: 600px) {
        .tab {
          flex: 0 0 auto;
          min-width: 120px;
        }
      }

      .tab:hover {
        background: var(--pg-hover);
      }

      .tab.selected {
        color: var(--pg-text);
      }

      .tab.selected::after {
        content: "";
        position: absolute;
        inset-inline: 0;
        bottom: 0;
        height: 4px;
        background: var(--pg-accent);
      }

      .tab:focus-visible {
        outline-offset: -4px;
      }
    `]}_select(e){this.dispatchEvent(new CustomEvent("pg-tab",{detail:e,bubbles:!0,composed:!0}))}_onKeydown(e,t){let n=Hn(t,e.key,this.rtl===!0);n!==t&&(e.preventDefault(),this._focusActiveOnUpdate=!0,this._select(n))}updated(e){this._focusActiveOnUpdate&&e.has("active")&&(this._focusActiveOnUpdate=!1,this._focusActive())}_focusActive(){this.renderRoot.querySelector("button.selected")?.focus()}render(){let e=this.lang??"en",t=this.ids??[];return o`<div class="strip" role="tablist" aria-label=${i(e,"tab.label")}>
      ${t.map(n=>{let s=n===this.active;return o`<button
          id=${`tab-${n}`}
          class="tab ${s?"selected":""}"
          role="tab"
          type="button"
          aria-selected=${s?"true":"false"}
          aria-controls=${`panel-${n}`}
          tabindex=${s?"0":"-1"}
          @click=${()=>this._select(n)}
          @keydown=${l=>this._onKeydown(l,n)}
        >${i(e,`tab.${n}`)}</button>`})}
    </div>`}};customElements.get("pg-tabs")||customElements.define("pg-tabs",Kt);var Ht=class extends f{static{this.properties={label:{type:String},preview:{type:Boolean},emphasis:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: inline-flex;
      }

      .chip {
        box-sizing: border-box;
        display: inline-flex;
        align-items: center;
        min-height: 24px;
        padding: 0 8px;
        border: 1px solid transparent;
        border-radius: 8px;
        background: var(--pg-chip);
        color: var(--pg-text);
      }

      .chip.preview {
        border-style: dashed;
        border-color: var(--pg-control-border);
      }

      /* The emphasis variant (S16): the default chip's transparent 1 px border
         turns accent, so the box does not change size. */
      .chip.emphasis {
        border-color: var(--pg-accent);
      }

      /* The tokens.ts forced-colors rule comes first in the cascade and loses to
         this component's later .chip border declaration (and the more specific
         .chip.emphasis), so the CanvasText chip border is reasserted here, after
         the component rules, for the default, preview (still dashed) and
         emphasis chips. */
      @media (forced-colors: active) {
        .chip,
        .chip.preview,
        .chip.emphasis {
          border-color: CanvasText;
        }
      }
    `]}render(){let r=this.preview&&!this.emphasis?"preview":"",e=this.emphasis?"emphasis":"";return o`
      <span class="chip pg-term ${r} ${e}">${this.label}</span>
    `}};customElements.get("pg-chip")||customElements.define("pg-chip",Ht);var Bt=class extends f{static{this.properties={lang:{type:String},row:{attribute:!1},selected:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .row {
        position: relative;
        box-sizing: border-box;
        display: flex;
        flex-direction: column;
        gap: 4px;
        width: 100%;
        min-height: 64px;
        padding: 8px 16px;
        border: 1px solid transparent;
        border-radius: 8px;
        background: transparent;
        color: inherit;
        font-family: inherit;
        text-align: start;
        cursor: pointer;
      }

      .row:hover {
        background: var(--pg-hover);
      }

      .row.selected {
        background: var(--pg-selected);
      }

      .row.selected::before {
        content: "";
        position: absolute;
        inset-block: 0;
        inset-inline-start: 0;
        width: 4px;
        background: var(--pg-accent);
        border-start-start-radius: 8px;
        border-end-start-radius: 8px;
      }

      .row:focus-visible {
        outline-offset: -4px;
      }

      .name {
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        color: var(--pg-text-2);
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 4px;
      }
    `]}_meta(r){let e=i(r,"common.na"),t=this.row.runs===null?e:k(r,"row.runs",this.row.runs),n;return this.row.status==="capture_preview"?n=this.row.examples===null?e:k(r,"row.examples",this.row.examples):n=this.row.share_train===null?e:i(r,"row.share",{pct:re(r,this.row.share_train)??e}),`${n} · ${t}`}_chips(r){let e=this.row,t=[];if((e.status==="preview"||e.status==="capture_preview")&&t.push(o`<pg-chip preview .label=${i(r,"chip.preview")}></pg-chip>`),e.status==="capture_preview"&&t.push(o`<pg-chip .label=${i(r,"chip.capture")}></pg-chip>`),e.overlaps!==null){let n=e.overlaps.device?i(r,"chip.overlaps",{device:e.overlaps.device}):i(r,"chip.overlaps_unknown");t.push(o`<pg-chip .label=${n}></pg-chip>`)}return e.similar_dismissed&&t.push(o`<pg-chip .label=${i(r,"chip.similar_dismissed")}></pg-chip>`),e.aliases_count>0&&t.push(o`<pg-chip .label=${i(r,"chip.merged",{n:e.aliases_count})}></pg-chip>`),e.plug_session_active&&t.push(o`<pg-chip .label=${i(r,"chip.plug_session")}></pg-chip>`),e.merge_outcome!=null&&t.push(o`<pg-chip .label=${i(r,"chip.merge_returned")}></pg-chip>`),t}_onClick(){this.dispatchEvent(new CustomEvent("pg-select",{detail:this.row.signature_id,bubbles:!0,composed:!0}))}render(){if(!this.row)return c;let r=this.lang??"en",e=this._chips(r);return o`
      <button
        class="row ${this.selected?"selected":""}"
        type="button"
        aria-current=${this.selected?"true":c}
        @click=${this._onClick}
      >
        <span class="name pg-heading"
          >${this.row.name??i(r,"candidate.unnamed")}</span
        >
        <span class="meta pg-label">${this._meta(r)}</span>
        ${e.length?o`<span class="chips">${e}</span>`:c}
      </button>
    `}};customElements.get("pg-candidate-row")||customElements.define("pg-candidate-row",Bt);var Ut=class extends f{static{this.properties={lang:{type:String},rows:{attribute:!1},total:{type:Number},truncated:{type:Boolean},selected:{type:String},mergeHidden:{type:Number}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .heading {
        margin: 0 0 4px;
        color: var(--pg-text);
      }

      .note {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .rows {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .truncated {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .hidden-note {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `]}focusRow(r){let t=Array.from(this.renderRoot.querySelectorAll("pg-candidate-row")).find(s=>s.row?.signature_id===r);if(!t)return;(t.shadowRoot?.querySelector("button")??t).focus()}focusHeading(){this.renderRoot.querySelector(".heading")?.focus()}_onSelect(r){r.stopPropagation(),this.dispatchEvent(new CustomEvent("pg-select",{detail:r.detail,bubbles:!0,composed:!0}))}render(){let r=this.lang??"en",e=this.rows??[];return o`
      <h2 class="heading pg-heading" tabindex="-1">
        ${i(r,"list.heading_count",{n:this.total??e.length})}
      </h2>
      <p class="note pg-label">${i(r,"list.note")}</p>
      <ul class="rows" @pg-select=${this._onSelect}>
        ${e.map(t=>o`<li>
            <pg-candidate-row
              .lang=${r}
              .row=${t}
              .selected=${t.signature_id===this.selected}
            ></pg-candidate-row>
          </li>`)}
      </ul>
      ${this.mergeHidden>=1?o`<p class="hidden-note pg-label">
            ${k(r,"mrg.review_note",this.mergeHidden)}
          </p>`:c}
      ${this.truncated?o`<p class="truncated pg-label">
            ${i(r,"list.truncated",{shown:e.length,total:this.total})}
          </p>`:c}
    `}};customElements.get("pg-candidate-list")||customElements.define("pg-candidate-list",Ut);function Je(a){return a.unvalidated?"dev.chip.unvalidated":a.via==="plug_session"?"dev.chip.validated_session":a.via==="class_holdout"?"dev.chip.validated_class":"dev.chip.unvalidated"}function xi(a){return a.unvalidated===!1&&typeof a.error_pct=="number"?"dev.row.error":"dev.row.no_figure"}var ya=["match_score_low","edges_refused","validation_error_rising"];function $i(a){return a.detected?{detected:!0,chip:"dev.chip.drift",reasonKey:ya.includes(a.reason??"")?`drift.reason.${a.reason}`:"drift.reason.unknown",reasonCode:a.reason}:{detected:!1,bodyKey:a.evidence==="sufficient"?"drift.none":"drift.insufficient"}}function ki(a){return`report.state.${a}`}function Si(a){return a!=="none"}var xa=4;function $a(a,r){let e=10**r;return Math.round(a*e)/e}function Ei(a){let r=typeof a.active_S=="number"?a.active_S:null,e=typeof a.proposed_S=="number"?a.proposed_S:null,t=r===null||e===null?null:$a(e-r,xa);return{active:r,proposed:e,change:t}}function Ci(a){return a==="learning"?"prop.source.learning":a==="capture"?"prop.source.capture":a==="merge"?"prop.source.merge":"prop.source.unknown"}function Di(a){return a==="learning_split_val"?"prop.score_note":a==="merge_holdout"?"prop.score_note.merge_holdout":"prop.score_basis_unknown"}function Li(a,r,e,t){let n=Le(r,t);if(n===null)return null;let s=Le(e,t);return s===null||s===n?n:i(a,"prop.mrg.range",{first:n,last:s})}var ka=["gate_failed","ab_failed","retention_failed","refit_error","discarded","target_gone","run_dismissed","undone","insufficient_data"];function Ri(a){return ka.includes(a??"")?`mrg.out.reason.${a}`:"mrg.out.reason.unknown"}var Vt=class extends f{static{this.properties={label:{type:String}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .notice {
        box-sizing: border-box;
        display: flex;
        align-items: flex-start;
        gap: 12px;
        padding: 16px;
        border-inline-start: 4px solid var(--pg-control-border);
        border-radius: 8px;
        background: var(--pg-chip);
        color: var(--pg-text);
      }

      pg-icon {
        flex: 0 0 auto;
        width: 20px;
        height: 20px;
      }
    `]}render(){return o`<div class="notice" role="note">
      <pg-icon icon="information-outline"></pg-icon>
      <span class="pg-body">${this.label}<slot></slot></span>
    </div>`}};customElements.get("pg-notice")||customElements.define("pg-notice",Vt);function Ti(a,r,e){return a==null||!Array.isArray(a.counts)||a.tz!==e?"unavailable":r>0?"table":"none"}function Pi(a,r){let e=Math.max(0,Math.floor(a)),t=Math.max(0,Math.floor(r));return e===0||t===0?0:e*3<=t?1:e*3<=t*2?2:3}function Mi(a){let r=Math.max(0,Math.floor(a)),e=Math.floor(r/3),t=Math.floor(2*r/3),n=[{level:1,from:1,to:e},{level:2,from:e+1,to:t},{level:3,from:t+1,to:r}],s=[{level:0,from:0,to:0}];for(let l of n)l.from<=l.to&&s.push(l);return s}var Sa=640;function Ai(a){return a>=Sa?"weekdays":"hours"}function zi(a){let r=0;for(let e of a?.counts??[])for(let t of e)t>r&&(r=t);return r}function qi(a){let r=t=>String(t).padStart(2,"0"),e=(Math.floor(a)%24+24)%24;return[`${r(e)}:00`,`${r((e+1)%24)}:00`]}var Ot=[0,1,2,3,4,5,6],It=Array.from({length:24},(a,r)=>r),Gt=class extends f{constructor(){super(...arguments);this._cw=0;this._observer=null}static{this.properties={lang:{type:String},heat:{attribute:!1},_cw:{state:!0}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        clip: rect(0 0 0 0);
        clip-path: inset(50%);
        overflow: hidden;
        white-space: nowrap;
      }

      table {
        border-collapse: collapse;
        table-layout: fixed;
        width: 100%;
        font-variant-numeric: tabular-nums;
      }

      th,
      td {
        box-sizing: border-box;
        padding: 0;
        border: 1px solid var(--pg-chart-grid);
        text-align: center;
        font-weight: 400;
      }

      th {
        height: 24px;
        color: var(--pg-chart-label);
      }

      th.corner-head,
      th.rowhead {
        width: 40px;
        text-align: left;
        padding-left: 4px;
        overflow: hidden;
      }

      table.by-weekday td {
        height: 28px;
      }

      table.by-hour td {
        height: 20px;
      }

      td.l1 {
        background: var(--pg-heat-1);
        color: var(--pg-text);
      }

      td.l2 {
        background: var(--pg-heat-2);
        color: var(--pg-text);
      }

      td.l3 {
        background: var(--pg-heat-3);
        color: var(--pg-on-accent);
        font-weight: 500;
      }

      .legend {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin-top: 8px;
        color: var(--pg-text-2);
      }

      .entry {
        display: inline-flex;
        align-items: center;
        gap: 4px;
      }

      .swatch {
        box-sizing: border-box;
        width: 16px;
        height: 16px;
        border: 1px solid var(--pg-chart-grid);
        background: var(--pg-surface);
      }

      .swatch.l1 {
        background: var(--pg-heat-1);
      }

      .swatch.l2 {
        background: var(--pg-heat-2);
      }

      .swatch.l3 {
        background: var(--pg-heat-3);
      }

      @media (forced-colors: active) {
        th,
        td,
        .swatch {
          border: 1px solid CanvasText;
        }
      }
    `]}firstUpdated(){this._observe()}updated(e){e.has("heat")&&this._measure()}disconnectedCallback(){super.disconnectedCallback(),this._observer?.disconnect(),this._observer=null}_observe(){if(typeof ResizeObserver>"u"){this._measure();return}this._observer=new ResizeObserver(e=>{let t=e[0]?.contentRect?.width??this.clientWidth;t!==this._cw&&(this._cw=t)}),this._observer.observe(this),this._measure()}_measure(){let e=this.clientWidth;e>0&&e!==this._cw&&(this._cw=e)}_cell(e,t,n,s,l){let d=Pi(s,l),[p,u]=qi(n),m=Z(e,[t]),w=i(e,s===1?"heat.cell.one":"heat.cell.other",{day:m,from:p,to:u,n:s});return o`<td
      class="l${d}"
      title=${w}
      aria-label=${w}
    >
      ${s>0?s:c}
    </td>`}_weekdaysTable(e,t,n){return o`
      <table class="by-weekday" aria-label=${i(e,"heat.table_label")}>
        <thead>
          <tr>
            <th class="pg-term corner-head" scope="col">
              <span class="visually-hidden">${i(e,"heat.corner")}</span>
            </th>
            ${It.map(s=>o`<th class="pg-term" scope="col">
                ${String(s).padStart(2,"0")}
              </th>`)}
          </tr>
        </thead>
        <tbody>
          ${Ot.map(s=>o`
              <tr>
                <th class="pg-term rowhead" scope="row">
                  ${Z(e,[s])}
                </th>
                ${It.map(l=>this._cell(e,s,l,t.counts[s]?.[l]??0,n))}
              </tr>
            `)}
        </tbody>
      </table>
    `}_hoursTable(e,t,n){return o`
      <table class="by-hour" aria-label=${i(e,"heat.table_label")}>
        <thead>
          <tr>
            <th class="pg-term corner-head" scope="col">
              <span class="visually-hidden">${i(e,"heat.corner")}</span>
            </th>
            ${Ot.map(s=>o`<th class="pg-term" scope="col">
                ${Z(e,[s])}
              </th>`)}
          </tr>
        </thead>
        <tbody>
          ${It.map(s=>o`
              <tr>
                <th class="pg-term rowhead" scope="row">
                  ${String(s).padStart(2,"0")}
                </th>
                ${Ot.map(l=>this._cell(e,l,s,t.counts[l]?.[s]??0,n))}
              </tr>
            `)}
        </tbody>
      </table>
    `}_rangeText(e){return e.from===e.to?`${e.from}`:`${e.from}–${e.to}`}_legend(e,t){return o`
      <div class="legend pg-label">
        <span>${i(e,"heat.legend")}</span>
        ${Mi(t).map(n=>o`<span class="entry">
            <span class="swatch l${n.level}" aria-hidden="true"></span>
            <span>${this._rangeText(n)}</span>
          </span>`)}
      </div>
    `}render(){let e=this.lang??"en",t=this.heat;if(!t||!Array.isArray(t.counts))return c;let n=zi(t),s=Ai(this._cw)==="weekdays"?this._weekdaysTable(e,t,n):this._hoursTable(e,t,n);return o`${s}${this._legend(e,n)}`}};customElements.get("pg-heatmap")||customElements.define("pg-heatmap",Gt);var Ni=5,Ea=0,Ca="⁨",Da="⁩",Wt=class extends f{constructor(){super(...arguments);this._expanded=!1;this._showAll=!1;this._regionId=`pg-dismissed-${Ea+=1}`}static{this.properties={lang:{type:String},tz:{type:String},dismissed:{attribute:!1},targetKey:{type:String},pendingId:{type:String},offline:{type:Boolean},_expanded:{state:!0},_showAll:{state:!0}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      /* The 8 px gap under the runs list lives on this inner wrapper, never on
         the host: the host stays in the DOM while render() returns nothing for
         an empty list, and a host margin would show through as stray space
         (review round 3, #5). */
      .stack {
        margin-top: 8px;
      }

      .disclosure {
        justify-self: start;
      }

      .panel[hidden] {
        display: none;
      }

      .panel {
        margin-top: 8px;
      }

      .note {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .list {
        margin: 0;
        padding: 0;
        list-style: none;
      }

      .row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        padding: 8px 0;
        border-bottom: 1px solid var(--pg-divider);
      }

      .text {
        flex: 1 1 160px;
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .when {
        font-weight: 500;
        color: var(--pg-text);
      }

      .meta,
      .prov {
        color: var(--pg-text-2);
      }

      .meta {
        display: inline-flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
      }

      .prov {
        overflow-wrap: anywhere;
      }

      .restore {
        flex: 0 0 auto;
        margin-inline-start: auto;
      }

      /* Below ~240 px of row width the Restore button wraps beneath the text. */
      @container (max-width: 240px) {
        .restore {
          margin-inline-start: 0;
        }
      }

      .toggle {
        margin-top: 8px;
      }
    `]}_onToggle(){this._expanded=!this._expanded}_onShowAll(){this._showAll=!this._showAll}_restore(e){this.offline||this.dispatchEvent(new CustomEvent("pg-occurrence-restore",{detail:{id:e},bubbles:!0,composed:!0}))}focusRestore(e){let n=[...this.renderRoot.querySelectorAll("pg-button[data-id]")].find(l=>l.getAttribute("data-id")===e)??null;if(!this._expanded){this.focusDisclosure();return}if(n===null){this.focusDisclosure();return}(n.shadowRoot?.querySelector("button")??n).focus()}focusDisclosure(){let e=this.renderRoot.querySelector("pg-button.disclosure");(e?.shadowRoot?.querySelector("button")??e)?.focus()}willUpdate(e){if(e.has("targetKey")){let t=e.get("targetKey");We(t,this.targetKey)&&(this._expanded=!1,this._showAll=!1)}}_provenance(e,t){let n=i(e,"common.na"),s=t.owner?.name??n,l=t.owner?ri(t.owner):"occ.from_gone";return i(e,l,{name:`${Ca}${s}${Da}`})}_row(e,t){let n=i(e,"common.na"),s=S(t.start_ms,this.tz,e)??n,l=t.id===this.pendingId;return o`
      <li class="row">
        <div class="text">
          <span class="when pg-body">${s}</span>
          <span class="meta pg-label">
            <span>${z(t.dur_s)??n}</span>
            <span>·</span>
            <span>${N(t.step_w)??n}</span>
            <span>·</span>
            <span>${H(e,t.energy_wh)??n}</span>
            ${t.captured?o`<pg-chip
                  .label=${i(e,"runs.source.captured")}
                ></pg-chip>`:c}
          </span>
          <span class="prov pg-label">${this._provenance(e,t)}</span>
        </div>
        <pg-button
          class="restore"
          variant="text"
          focus="inset"
          data-id=${t.id}
          .disabled=${this.offline||l}
          .label=${l?i(e,"occ.restore_pending"):i(e,"occ.restore")}
          .ariaLabel=${i(e,"occ.restore_aria",{when:s})}
          @click=${()=>this._restore(t.id)}
        ></pg-button>
      </li>
    `}render(){let e=this.dismissed??[];if(e.length===0)return c;let t=this.lang??"en",n=e.length,s=this._showAll?e:e.slice(0,Ni);return o`
      <div class="stack">
        <pg-button
          class="disclosure"
          variant="text"
          data-disclosure
          .icon=${this._expanded?"chevron-up":"chevron-down"}
          .label=${i(t,"occ.section",{n})}
          aria-expanded=${this._expanded?"true":"false"}
          aria-controls=${this._regionId}
          @click=${this._onToggle}
        ></pg-button>
        <div class="panel" id=${this._regionId} ?hidden=${!this._expanded}>
          <p class="note pg-label">${i(t,"occ.global_note")}</p>
          <ul class="list" aria-label=${i(t,"occ.list_label",{n})}>
            ${s.map(l=>this._row(t,l))}
          </ul>
          ${e.length>Ni?o`<pg-button
                class="toggle"
                variant="text"
                .label=${this._showAll?i(t,"runs.show_less"):i(t,"runs.show_all",{n})}
                @click=${this._onShowAll}
              ></pg-button>`:c}
        </div>
      </div>
    `}};customElements.get("pg-dismissed-list")||customElements.define("pg-dismissed-list",Wt);var Ki=5,Ft=class extends f{constructor(){super(...arguments);this._expanded=!1}static{this.properties={lang:{type:String},tz:{type:String},occurrences:{attribute:!1},nTotal:{type:Number},targetKey:{type:String},dismissedCount:{type:Number},dismissed:{attribute:!1},pendingRestoreId:{type:String},belowMin:{attribute:!1},pendingStart:{type:Number},offline:{type:Boolean},_expanded:{state:!0}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .heading {
        margin: 0 0 8px;
      }

      .none {
        margin: 0;
        color: var(--pg-text-2);
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        clip: rect(0 0 0 0);
        clip-path: inset(50%);
        overflow: hidden;
        white-space: nowrap;
      }

      .table {
        font-variant-numeric: tabular-nums;
      }

      .rhead,
      .rrow {
        display: grid;
        grid-template-columns: 1.8fr 1fr 1fr 1fr 1.6fr max-content;
        gap: 8px;
        padding-block: 0;
        border-bottom: 1px solid var(--pg-divider);
        align-items: center;
        overflow-wrap: anywhere;
      }

      .rhead {
        padding-block: 8px;
        color: var(--pg-text-2);
      }

      .rrow {
        min-height: 44px;
      }

      .cell {
        min-width: 0;
      }

      .source-text {
        color: var(--pg-text);
      }

      /* The German "Lauf verwerfen" wraps to two lines before it truncates
         (UI-SPEC S17); the button label keeps its own box. */
      .action {
        justify-self: end;
      }

      /* S17: the Action column has no visible header. The cell must stay in the
         grid flow so the header reserves the same sixth column as the body rows:
         a position:absolute (visually-hidden) cell collapses the column and
         shifts every label (review round 2, #2). The spacer reproduces the
         dismiss button's box (same label, font and inline padding) but stays
         invisible, so the header column tracks the button's width; the
         visually-hidden runs.col.action text still names the column for AT. */
      .action-head {
        justify-self: end;
      }

      .action-spacer {
        visibility: hidden;
        display: inline-block;
        padding-inline: 16px;
        border: 1px solid transparent;
        font-size: 14px;
        font-weight: 500;
        line-height: 1.5;
      }

      .more {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .toggle {
        margin-top: 8px;
      }

      .below-min {
        margin-top: 8px;
      }

      @container (max-width: 559px) {
        .rhead {
          position: absolute;
          width: 1px;
          height: 1px;
          margin: -1px;
          padding: 0;
          border: 0;
          clip: rect(0 0 0 0);
          clip-path: inset(50%);
          overflow: hidden;
          white-space: nowrap;
        }

        .rrow {
          grid-template-columns: max-content max-content max-content 1fr;
          gap: 4px 8px;
          min-height: 44px;
          padding-block: 4px;
        }

        .rrow .when {
          grid-column: 1 / 4;
          font-weight: 500;
          color: var(--pg-text);
        }

        .rrow .action {
          grid-column: 4;
          grid-row: 1;
          justify-self: end;
        }

        .rrow .dur::after,
        .rrow .step::after {
          content: " ·";
          color: var(--pg-text-2);
        }

        .rrow .source {
          justify-self: end;
        }
      }
    `]}_source(e,t){return t.captured&&t.detected===!1?o`<pg-chip
        .label=${i(e,"runs.source.captured_unmatched")}
      ></pg-chip>`:t.captured?o`<pg-chip .label=${i(e,"runs.source.captured")}></pg-chip>`:o`<span class="source-text"
      >${i(e,"runs.source.detected")}</span
    >`}_onToggle(){this._expanded=!this._expanded}_dismiss(e){this.offline||e.start_ms===null||e.start_ms===void 0||this.dispatchEvent(new CustomEvent("pg-occurrence-dismiss",{detail:{start_ms:e.start_ms,plug_labelled:e.plug_labelled===!0,when_ms:e.start_ms,origin:"row"},bubbles:!0,composed:!0}))}focusRun(e){let t=this.renderRoot.querySelector(`pg-button[data-start="${e}"]`);(t?.shadowRoot?.querySelector("button")??t)?.focus()}focusHeading(){this.renderRoot.querySelector("h4.heading")?.focus()}focusRestore(e){this.renderRoot.querySelector("pg-dismissed-list")?.focusRestore(e)}focusDisclosure(){this.renderRoot.querySelector("pg-dismissed-list")?.focusDisclosure()}willUpdate(e){if(e.has("targetKey")){let t=e.get("targetKey");We(t,this.targetKey)&&(this._expanded=!1)}}render(){let e=this.lang??"en",t=this.occurrences??[],n=this._expanded?t:t.slice(0,Ki),s=this.nTotal??t.length,l=i(e,"common.na"),p=(this.dismissedCount??0)>0?"runs.all_dismissed":"runs.none";return o`
      <h4 class="heading pg-heading" tabindex="-1">
        ${i(e,"runs.heading")}
      </h4>
      ${t.length===0?o`<p class="none pg-body">${i(e,p)}</p>`:o`
            <div class="table" role="table">
              <div class="rhead pg-term" role="row">
                <span class="cell" role="columnheader"
                  >${i(e,"runs.col.when")}</span
                >
                <span class="cell" role="columnheader"
                  >${i(e,"runs.col.duration")}</span
                >
                <span class="cell" role="columnheader"
                  >${i(e,"runs.col.step")}</span
                >
                <span class="cell" role="columnheader"
                  >${i(e,"runs.col.energy")}</span
                >
                <span class="cell" role="columnheader"
                  >${i(e,"runs.col.source")}</span
                >
                <span class="cell action-head" role="columnheader">
                  <span class="visually-hidden">${i(e,"runs.col.action")}</span>
                  <span class="action-spacer" aria-hidden="true"
                    >${i(e,"occ.dismiss")}</span
                  >
                </span>
              </div>
              ${n.map(u=>{let m=u.start_ms??null,v=m!==null&&m===this.pendingStart,w=S(m,this.tz,e)??l;return o`
                  <div class="rrow pg-body" role="row">
                    <span class="cell when" role="cell">${w}</span>
                    <span class="cell dur" role="cell"
                      >${z(u.dur_s)??l}</span
                    >
                    <span class="cell step" role="cell"
                      >${N(u.step_w)??l}</span
                    >
                    <span class="cell energy" role="cell"
                      >${H(e,u.energy_wh)??l}</span
                    >
                    <span class="cell source" role="cell"
                      >${this._source(e,u)}</span
                    >
                    <span class="cell action" role="cell">
                      <pg-button
                        variant="text"
                        focus="inset"
                        data-start=${m??c}
                        .label=${v?i(e,"occ.dismiss_pending"):i(e,"occ.dismiss")}
                        .ariaLabel=${i(e,"occ.dismiss_aria",{when:w})}
                        .disabled=${this.offline||v||m===null}
                        @click=${()=>this._dismiss(u)}
                      ></pg-button>
                    </span>
                  </div>
                `})}
            </div>
            ${t.length>Ki?o`<pg-button
                  class="toggle"
                  variant="text"
                  .label=${this._expanded?i(e,"runs.show_less"):i(e,"runs.show_all",{n:t.length})}
                  @click=${this._onToggle}
                ></pg-button>`:c}
            ${s>t.length?o`<p class="more pg-label">
                  ${i(e,"runs.more",{n:s-t.length})}
                </p>`:c}
          `}
      <pg-dismissed-list
        .lang=${e}
        .tz=${this.tz}
        .dismissed=${this.dismissed??[]}
        .targetKey=${this.targetKey}
        .pendingId=${this.pendingRestoreId}
        .offline=${this.offline}
      ></pg-dismissed-list>
      ${this.belowMin?o`<pg-notice
            class="below-min"
            .label=${k(e,"occ.below_min",this.belowMin.n,{min:this.belowMin.min})}
          ></pg-notice>`:c}
    `}};customElements.get("pg-runs-table")||customElements.define("pg-runs-table",Ft);var Zt=class extends f{static{this.properties={lang:{type:String},tz:{type:String},evidence:{attribute:!1},checking:{type:Boolean},targetKey:{type:String},pendingStart:{type:Number},pendingRestoreId:{type:String},offline:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .head {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        margin: 0 0 16px;
      }

      .heading {
        margin: 0;
      }

      .caveat {
        color: var(--pg-text-2);
      }

      .message {
        margin: 0;
        color: var(--pg-text);
      }

      .check {
        margin-top: 8px;
      }

      .sections {
        display: flex;
        flex-direction: column;
        gap: 24px;
      }

      h4 {
        margin: 0 0 8px;
      }

      .grid {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 0;
      }

      .grid > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      @container (min-width: 600px) {
        .grid {
          grid-template-columns: 1fr 1fr;
        }
      }

      dt {
        color: var(--pg-text-2);
      }

      dd {
        margin: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      .basis {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .hints {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }

      .heat-caption {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .heat-none {
        margin: 0;
        color: var(--pg-text);
      }

      .heat-unavailable {
        margin: 0;
        color: var(--pg-text-2);
      }

      /* The S22 item 3 recompute line: a neutral Label line between Recent runs
         and Rhythm, never dimming the sections below (Phase 10 rule). */
      .recompute {
        margin: 0;
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }
    `]}get _data(){let r=this.evidence;return r&&r.state==="ready"&&r.data?r.data:null}_onCheck(){this.checking||this.dispatchEvent(new CustomEvent("pg-check",{bubbles:!0,composed:!0}))}_runsTable(){return this.renderRoot.querySelector("pg-runs-table")}focusRun(r){this._runsTable()?.focusRun(r)}focusHeading(){this._runsTable()?.focusHeading()}focusRestore(r){this._runsTable()?.focusRestore(r)}focusDisclosure(){this._runsTable()?.focusDisclosure()}_overview(r,e){let t=i(r,"common.na"),n=e?.n_captured??0,s=e?.window?.observed_days,l=e?.window?.n_days;return o`
      <dl class="grid">
        <div>
          <dt class="pg-term">${i(r,"ov.runs")}</dt>
          <dd class="pg-body">${e?.n_runs??t}</dd>
        </div>
        ${n>0?o`<div>
              <dt class="pg-term">${i(r,"ov.captured")}</dt>
              <dd class="pg-body">${n}</dd>
            </div>`:c}
        <div>
          <dt class="pg-term">${i(r,"ov.first")}</dt>
          <dd class="pg-body">
            ${S(e?.first_ms,this.tz,r)??t}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${i(r,"ov.last")}</dt>
          <dd class="pg-body">${S(e?.last_ms,this.tz,r)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(r,"ov.observed")}</dt>
          <dd class="pg-body">
            ${s===void 0||l===void 0?t:i(r,"ov.observed_value",{observed:s,days:l})}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${i(r,"ov.tz")}</dt>
          <dd class="pg-body">${e?this.tz:t}</dd>
        </div>
      </dl>
    `}_rhythm(r,e){let t=i(r,"common.na"),n=In(e.rhythm??null);if(n.tooFew)return o`<p class="pg-body">
        ${i(r,"rhythm.too_few",{n:e.n_runs??0,min:e.rhythm_min_runs??0})}
      </p>`;let s=e.rhythm,l=n.tod==="rhythm.tod_range"&&s?.tod?i(r,"rhythm.tod_range",{from:ce(s.tod.from_min)??t,to:ce(s.tod.to_min)??t}):i(r,n.tod),d=n.weekdays==="rhythm.weekdays_top"?i(r,"rhythm.weekdays_top",{days:Z(r,s?.weekdays??[])}):i(r,n.weekdays),p=i(r,"rhythm.basis",{n:e.n_runs??0,d:e.window?.observed_days??0});return o`
      <dl class="grid">
        <div>
          <dt class="pg-term">${i(r,"rhythm.freq")}</dt>
          <dd class="pg-body">
            ${i(r,"rhythm.freq_value",{perDay:E(r,s?.runs_per_day,1)??t,perWeek:E(r,s?.runs_per_week,1)??t})}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${i(r,"rhythm.tod")}</dt>
          <dd class="pg-body">${l}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(r,"rhythm.weekdays")}</dt>
          <dd class="pg-body">${d}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(r,"rhythm.gap")}</dt>
          <dd class="pg-body">${De(s?.gap_median_s)??t}</dd>
        </div>
      </dl>
      <p class="basis pg-label">${p}</p>
    `}_heat(r,e){let t=e.n_runs??0,n=e.heat??null,s=Ti(n,t,this.tz);return s==="unavailable"?o`<p class="heat-unavailable pg-body">
        ${i(r,"heat.unavailable")}
      </p>`:s==="none"?o`<p class="heat-none pg-body">${i(r,"heat.none")}</p>`:o`
      <p class="heat-caption pg-label">
        ${k(r,"heat.caption",t,{tz:this.tz})}
      </p>
      <pg-heatmap .lang=${r} .heat=${n}></pg-heatmap>
    `}_profile(r,e){let t=i(r,"common.na"),n=e.profile,s=n?.phase,l=s?`L${String(s).slice(-1).toUpperCase()}`:t;return o`
      <dl class="grid">
        <div>
          <dt class="pg-term">${i(r,"profile.step")}</dt>
          <dd class="pg-body">${N(n?.step_w?.p50)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(r,"profile.duration")}</dt>
          <dd class="pg-body">${z(n?.dur_s?.p50)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(r,"profile.per_run")}</dt>
          <dd class="pg-body">${H(r,n?.wh_per_run)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(r,"profile.per_day")}</dt>
          <dd class="pg-body">${H(r,n?.wh_per_day)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(r,"profile.phase")}</dt>
          <dd class="pg-body">${l}</dd>
        </div>
      </dl>
    `}_hintLabel(r,e,t,n){switch(e){case"few_runs":return i(r,"hint.few_runs",{n:t});case"wide_step_spread":return i(r,"hint.wide_step_spread");case"short_coverage":return i(r,"hint.short_coverage",{d:n});default:return i(r,"hint.unknown",{code:e})}}_hints(r,e){let t=e.hints??[];if(t.length===0)return o`<p class="pg-body">${i(r,"hints.none")}</p>`;let n=e.n_runs??0,s=e.window?.observed_days??0;return o`
      <div class="hints">
        ${t.map(l=>o`<pg-chip
            .label=${this._hintLabel(r,l,n,s)}
          ></pg-chip>`)}
      </div>
    `}render(){let r=this.lang??"en",e=this.evidence?.state??"none",t=this._data,n;return e==="pending"?n=o`
        <p class="message pg-body">${i(r,"evidence.pending")}</p>
        <pg-button
          class="check"
          variant="text"
          .label=${i(r,"evidence.pending_action")}
          .disabled=${this.checking||this.offline}
          @click=${this._onCheck}
        ></pg-button>
      `:e==="failed"?n=o`<p class="message pg-body">${i(r,"evidence.failed")}</p>`:e==="ready"&&t?n=o`
        <div class="sections">
          <section>${this._overview(r,t)}</section>
          <section>
            <pg-runs-table
              .lang=${r}
              .tz=${this.tz}
              .occurrences=${t.occurrences??[]}
              .nTotal=${t.n_total??t.occurrences?.length??0}
              .targetKey=${this.targetKey}
              .dismissedCount=${t.dismissed?.length??0}
              .dismissed=${t.dismissed??[]}
              .belowMin=${t.below_min??null}
              .pendingRestoreId=${this.pendingRestoreId}
              .pendingStart=${this.pendingStart}
              .offline=${this.offline}
            ></pg-runs-table>
          </section>
          ${t.recomputing===!0?o`<p class="recompute pg-label">
                ${i(r,"evidence.recomputing")}
                <pg-button
                  variant="text"
                  focus="inset"
                  .label=${i(r,"evidence.pending_action")}
                  .disabled=${this.checking||this.offline}
                  @click=${this._onCheck}
                ></pg-button>
              </p>`:c}
          <section>
            <h4 class="pg-heading">${i(r,"rhythm.heading")}</h4>
            ${this._rhythm(r,t)}
          </section>
          <section>
            <h4 class="pg-heading">${i(r,"heat.heading")}</h4>
            ${this._heat(r,t)}
          </section>
          <section>
            <h4 class="pg-heading">${i(r,"profile.heading")}</h4>
            ${this._profile(r,t)}
          </section>
          <section>
            <h4 class="pg-heading">${i(r,"hints.heading")}</h4>
            ${this._hints(r,t)}
          </section>
        </div>
      `:n=this._overview(r,null),o`
      <div class="head">
        <h3 class="heading pg-heading">${i(r,"evidence.heading")}</h3>
        <span class="caveat pg-label">${i(r,"evidence.caveat")}</span>
      </div>
      ${n}
    `}};customElements.get("pg-evidence")||customElements.define("pg-evidence",Zt);var jt=class extends f{static{this.properties={options:{attribute:!1},value:{type:String},ariaLabel:{attribute:"aria-label",type:String},disabled:{type:Boolean},full:{type:Boolean,reflect:!0}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .group {
        box-sizing: border-box;
        display: inline-flex;
        border: 1px solid var(--pg-control-border);
        border-radius: 8px;
        overflow: hidden;
      }

      button {
        box-sizing: border-box;
        min-height: 44px;
        min-width: 64px;
        padding-inline: 16px;
        border: 0;
        border-inline-start: 1px solid var(--pg-control-border);
        background: transparent;
        color: var(--pg-text);
        font-family: inherit;
        font-size: 14px;
        font-weight: 500;
        line-height: 1.5;
        cursor: pointer;
      }

      button:first-child {
        border-inline-start: 0;
      }

      button[aria-pressed="true"] {
        background: var(--pg-selected);
        border: 1px solid var(--pg-accent);
        box-shadow: inset 0 0 0 1px var(--pg-accent);
      }

      button[aria-disabled="true"] {
        color: var(--pg-text-2);
        cursor: not-allowed;
      }

      /* Full mode (S9 narrow): the group fills the row and the segments share
         it equally — 4 equal segments of 73.5 px at 294 px content. Equal grid
         tracks keep the segments pixel-equal whatever their borders are. */
      :host([full]) {
        width: 100%;
      }

      :host([full]) .group {
        display: grid;
        grid-auto-flow: column;
        grid-auto-columns: 1fr;
        width: 100%;
      }

      :host([full]) button {
        min-width: 0;
      }
    `]}_onSelect(r){this.disabled||r===this.value||this.dispatchEvent(new CustomEvent("pg-change",{detail:r,bubbles:!0,composed:!0}))}render(){return o`<div
      class="group"
      role="group"
      aria-label=${this.ariaLabel||c}
    >
      ${(this.options??[]).map(r=>o`<button
          type="button"
          aria-pressed=${r.value===this.value?"true":"false"}
          aria-disabled=${this.disabled?"true":c}
          @click=${()=>this._onSelect(r.value)}
        >
          ${r.label}
        </button>`)}
    </div>`}};customElements.get("pg-segmented")||customElements.define("pg-segmented",jt);var La=0,Xt=class extends f{constructor(){super(...arguments);this._w=0;this._ro=null;this._uid=`pg-gap-${La+=1}`}static{this.properties={mode:{type:String},trace:{attribute:!1},traces:{attribute:!1},spanMs:{type:Number},maxW:{type:Number},fallMs:{attribute:!1},ariaLabel:{type:String},lang:{type:String},height:{type:Number},fromMs:{attribute:!1},toMs:{attribute:!1},ticks:{attribute:!1},riseMs:{attribute:!1},fallMsAbs:{attribute:!1},windowFromMs:{attribute:!1},windowToMs:{attribute:!1},tz:{type:String}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      figure {
        margin: 0;
        display: block;
      }

      svg {
        display: block;
        width: 100%;
      }

      .topline,
      .gridline {
        stroke: var(--pg-chart-grid);
        stroke-width: 1;
      }

      .axis {
        stroke: var(--pg-chart-axis);
        stroke-width: 1;
      }

      .tick {
        stroke: var(--pg-chart-axis);
        stroke-width: 1;
      }

      .series {
        fill: none;
        stroke: var(--pg-chart-a);
        stroke-width: 1.5;
        stroke-linejoin: round;
        stroke-linecap: butt;
      }

      .series.b {
        stroke: var(--pg-chart-b);
      }

      .fall {
        stroke: var(--pg-text-2);
        stroke-width: 1;
        stroke-dasharray: 4 4;
      }

      .marker {
        stroke: var(--pg-text);
        stroke-width: 2;
      }

      .bracket {
        stroke: var(--pg-accent);
        stroke-width: 2;
        stroke-dasharray: 4 4;
      }

      text {
        fill: var(--pg-chart-label);
        font-size: 12px;
        font-weight: 400;
      }

      text.marker-caption {
        fill: var(--pg-text);
        font-weight: 500;
      }

      .unit,
      .axis-caption,
      .legend {
        margin: 0;
        color: var(--pg-chart-label);
      }

      .axis-caption,
      .legend {
        margin-top: 4px;
      }
    `]}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure()))}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null}firstUpdated(){this._observe(),this._measure()}updated(){this._observe(),this._measure()}_observe(){let e=this.renderRoot.querySelector("figure");e&&this._ro&&this._ro.observe(e)}_measure(){let e=this.renderRoot.querySelector("figure"),t=e?Math.round(e.getBoundingClientRect().width):0;t!==this._w&&(this._w=t,this.requestUpdate())}_seriesPath(e,t,n){let s=Te(e).map(l=>l.w===null?null:{x:t(l.t),y:n(l.w)});return ae(s)}_tile(){let e=Math.max(1,this._w),t=this.height??Ct,n=this.spanMs>0?this.spanMs:1,s=this.maxW>0?this.maxW:1,l=1,d=t-1,p=w=>w/n*e,u=w=>d-Math.min(1,Math.max(0,w/s))*(d-l),m=this.trace?this._seriesPath(this.trace,p,u):"",v=this.fallMs===null||this.fallMs===void 0?null:p(this.fallMs);return o`
      <figure>
        <svg
          width=${e}
          height=${t}
          viewBox="0 0 ${e} ${t}"
          role="img"
          aria-label=${this.ariaLabel||c}
        >
          ${y`<line class="topline" x1="0" y1=${l} x2=${e} y2=${l} vector-effect="non-scaling-stroke"></line>`}
          ${y`<line class="baseline axis" x1="0" y1=${d} x2=${e} y2=${d} vector-effect="non-scaling-stroke"></line>`}
          ${m?y`<path class="series" d=${m} vector-effect="non-scaling-stroke"></path>`:c}
          ${v!==null?y`<line class="fall" x1=${v} y1=${d} x2=${v} y2=${d-8} vector-effect="non-scaling-stroke"></line>`:c}
        </svg>
      </figure>
    `}_overlay(){let e=this.lang??"en",t=Math.max(1,this._w),n=oi("overlay",t),s=t>=540?200:176,l=q.left,d=q.top,p=this.spanMs>0?this.spanMs:1,u=this.maxW>0?this.maxW:1,m=t>=540?4:3,v=b=>l+b/p*n.w,w=b=>d+n.h-Math.min(1,Math.max(0,b/u))*n.h,x=ie(u,m),C=Fe(p,n.w),A=(this.traces??[]).filter(b=>b.trace!==null),K=!1,D=[];for(let b of A)if(b.trace){b.trace.gaps>0&&(K=!0);for(let B of je(Te(b.trace),p,n.w))D.push({x:l+B.x,w:B.w})}return o`
      <figure>
        <svg
          width=${t}
          height=${s}
          viewBox="0 0 ${t} ${s}"
          role="img"
          aria-label=${this.ariaLabel||c}
        >
          <defs>
            <pattern id=${this._uid} width="4" height="4" patternUnits="userSpaceOnUse">
              <circle cx="1" cy="1" r="0.5" fill="var(--pg-chart-hatch)"></circle>
            </pattern>
          </defs>
          ${x.map(b=>y`<line
              class="gridline"
              x1=${l}
              y1=${w(b)}
              x2=${l+n.w}
              y2=${w(b)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${D.map(b=>y`<rect
              x=${b.x}
              y=${d}
              width=${b.w}
              height=${n.h}
              fill=${`url(#${this._uid})`}
            ></rect>`)}
          ${A.map(b=>b.trace?y`<path
                  class="series"
                  d=${this._seriesPath(b.trace,v,w)}
                  vector-effect="non-scaling-stroke"
                ></path>`:c)}
          ${y`<line class="axis" x1=${l} y1=${d} x2=${l} y2=${d+n.h} vector-effect="non-scaling-stroke"></line>`}
          ${y`<line class="axis" x1=${l} y1=${d+n.h} x2=${l+n.w} y2=${d+n.h} vector-effect="non-scaling-stroke"></line>`}
          ${y`<text x=${l-8} y=${d-2} text-anchor="end">${i(e,"chart.unit")}</text>`}
          ${x.map(b=>y`<text x=${l-8} y=${w(b)+4} text-anchor="end"
              >${Math.round(b)}</text
            >`)}
          ${C.ticks.map(b=>y`<g>
              <line
                class="tick"
                x1=${v(b)}
                y1=${d+n.h}
                x2=${v(b)}
                y2=${d+n.h+4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${v(b)} y=${d+n.h+16} text-anchor="middle"
                >${Ze(b,C.unit,e)}</text
              >
            </g>`)}
        </svg>
        <p class="axis-caption pg-label">${i(e,"traces.axis_x")}</p>
        <p class="legend pg-label">
          ${k(e,"row.runs",A.length)}${K?o` · ${i(e,"chart.gap_legend")}`:c}
        </p>
      </figure>
    `}_absolute(){let e=this.lang??"en",t=this.tz??"UTC",n=Math.max(1,this._w),s=hi(n),l=n>=540?160:144,d=ne.left,p=ne.top,u=this.fromMs??0,m=this.toMs??0,v=this.maxW>0?this.maxW:1,w=2,x=T=>d+Ye(T,u,m,s.w),C=T=>p+s.h-Math.min(1,Math.max(0,T/v))*s.h,A=ie(v,w),K=this.trace?Xe(this.trace).map(T=>T.w===null?null:{x:x(T.t),y:C(T.w)}):[],D=ae(K),b=p-12,B=this.windowFromMs===null||this.windowFromMs===void 0?null:x(this.windowFromMs),G=this.windowToMs===null||this.windowToMs===void 0?null:x(this.windowToMs),L=this.riseMs===null||this.riseMs===void 0?null:x(this.riseMs),se=this.fallMsAbs===null||this.fallMsAbs===void 0?null:x(this.fallMsAbs);return o`
      <figure>
        <svg
          width=${n}
          height=${l}
          viewBox="0 0 ${n} ${l}"
          role="img"
          aria-label=${this.ariaLabel||c}
        >
          ${A.map(T=>y`<line
              class="gridline"
              x1=${d}
              y1=${C(T)}
              x2=${d+s.w}
              y2=${C(T)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${D?y`<path class="series" d=${D} vector-effect="non-scaling-stroke"></path>`:c}
          ${y`<line class="axis" x1=${d} y1=${p+s.h} x2=${d+s.w} y2=${p+s.h} vector-effect="non-scaling-stroke"></line>`}
          ${A.map(T=>y`<text x=${d-8} y=${C(T)+4} text-anchor="end"
              >${Math.round(T)}</text
            >`)}
          ${(this.ticks??[]).map(T=>{let X=x(T),Me=Ve(T,t,e);return y`<g>
              <line
                class="tick"
                x1=${X}
                y1=${p+s.h}
                x2=${X}
                y2=${p+s.h+4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${X} y=${p+s.h+16} text-anchor="middle">
                ${M(T,t)?.slice(0,5)??""}
              </text>
              ${Me?y`<text x=${X} y=${p+s.h+28} text-anchor="middle">${Me}</text>`:c}
            </g>`})}
          ${b!==null&&B!==null&&G!==null?y`<line class="bracket" x1=${B} y1=${b} x2=${G} y2=${b} vector-effect="non-scaling-stroke"></line>`:c}
          ${L!==null?y`<g>
                <line class="marker" x1=${L} y1=${p} x2=${L} y2=${p+s.h} vector-effect="non-scaling-stroke"></line>
                <text class="marker-caption" x=${L+8} y=${p-6}>${i(e,"result.on")}</text>
              </g>`:c}
          ${se!==null?y`<g>
                <line class="marker" x1=${se} y1=${p} x2=${se} y2=${p+s.h} vector-effect="non-scaling-stroke"></line>
                <text class="marker-caption" x=${se+8} y=${p-20}>${i(e,"result.off")}</text>
              </g>`:c}
        </svg>
      </figure>
    `}render(){return this.mode==="overlay"?this._overlay():this.mode==="absolute"?this._absolute():this._tile()}};customElements.get("pg-trace-chart")||customElements.define("pg-trace-chart",Xt);var Hi=8,Yt=class extends f{constructor(){super(...arguments);this._seq=0}static{this.properties={lang:{type:String},tz:{type:String},kind:{type:String},id:{type:String},evidence:{attribute:!1},disabled:{type:Boolean},pendingStart:{type:Number}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      h3 {
        margin: 0;
      }

      .intro,
      .note,
      .shown,
      .scale {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .view {
        margin-top: 16px;
      }

      .grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(136px, 1fr));
        gap: 16px;
        margin-top: 16px;
      }

      .tile {
        box-sizing: border-box;
        display: flex;
        flex-direction: column;
        margin: 0;
        padding: 8px;
        border: 1px solid var(--pg-divider);
        border-radius: 8px;
        background: var(--pg-surface);
      }

      .tile .cap {
        display: flex;
        flex-direction: column;
        gap: 0;
        min-height: 56px;
        margin: 4px 0;
        color: var(--pg-text);
      }

      .tile .cap .meta,
      .tile .cap .gaps {
        color: var(--pg-text-2);
      }

      /* The footer button is full width and sits at the bottom of the tile, so
         every footer in a grid row aligns at any caption length (UI-SPEC S18).
         A grid host stretches its (shadow) button to the tile width. */
      .tile .footer {
        display: grid;
        width: 100%;
        margin-top: auto;
      }

      .placeholder {
        box-sizing: border-box;
        height: 222px;
        border-radius: 8px;
        background: var(--pg-chip);
      }

      .aged {
        display: block;
        width: 100%;
        height: 96px;
      }

      .actions {
        display: flex;
        align-items: center;
        gap: 8px;
        margin-top: 16px;
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        clip: rect(0 0 0 0);
        clip-path: inset(50%);
        overflow: hidden;
        white-space: nowrap;
      }
    `]}_occurrences(){let t=this.evidence?.data?.occurrences;return Array.isArray(t)?t:[]}_starts(){let e=[];for(let t of this._occurrences())typeof t.start_ms=="number"&&e.push(t.start_ms);return e}_dismissedCount(){let e=this.evidence?.data?.dismissed;return Array.isArray(e)?e.length:0}_ready(){return this.evidence!==null&&this.evidence!==void 0&&this.evidence.state==="ready"&&this.evidence.data!==null}get _state(){return yi(this.kind??"candidate",this.id??"")}refresh(){let e=this._state;e.starts.length===0||e.collapsed||this._load("refresh")}_onLoad(){if(this.disabled)return;let e=this._state;if(e.collapsed&&e.runs.size>0){I(this.kind??"candidate",this.id??"",{...e,collapsed:!1}),this.requestUpdate();return}e.status==="loading"||e.status==="loading_more"||this._load("first")}_onMore(){this.disabled||this._state.status==="loading_more"||this._load("more")}_onHide(){I(this.kind??"candidate",this.id??"",{...this._state,collapsed:!0}),this.requestUpdate()}_onView(e){let t=e.detail;I(this.kind??"candidate",this.id??"",{...this._state,view:t==="overlay"?"overlay":"multiples"}),this.requestUpdate()}async _load(e){let t=h.hass,n=this.kind??"candidate",s=this.id??"";if(t===null||!s)return;let l=this._state,d=this._starts(),p;if(e==="first"?p=d.slice(0,Hi):e==="more"?p=ci(d,Dt(l.starts,d).length):p=[...l.starts],p.length===0)return;let u=++this._seq;e==="more"?I(n,s,{...l,status:"loading_more",failedKind:null}):e==="refresh"?I(n,s,{...l,status:"loading",failedKind:null}):I(n,s,{status:"loading",starts:p,runs:new Map,view:l.view,collapsed:!1,failedKind:null}),this.requestUpdate();try{let m=await mn(t,{kind:n,id:s},p);if(u!==this._seq)return;let v=this._state,x=e==="more"||e==="refresh"?new Map(v.runs):new Map;for(let A of m.traces)x.set(A.start_ms,A);let C=e==="more"?[...v.starts,...p]:p;I(n,s,{status:"ready",starts:C,runs:x,view:v.view,collapsed:!1,failedKind:null})}catch{if(u!==this._seq)return;I(n,s,{...this._state,status:"error",failedKind:e})}this.requestUpdate()}_onRetry(){this.disabled||this._load(this._state.failedKind??"first")}_domain(e){let t=0,n=0;for(let s of e){if(!s.trace)continue;let l=Te(s.trace);l.length>0&&(t=Math.max(t,l[l.length-1].t)),s.trace.max_w!==null&&(n=Math.max(n,s.trace.max_w))}return{spanMs:j(t),maxW:j(n)}}_orderedRuns(e){return Dt(e.starts,this._starts()).map(t=>e.runs.get(t)).filter(t=>t!==void 0)}_caption(e,t,n){let s=S(t.start_ms,this.tz,e)??i(e,"common.na"),l=z(t.dur_s??n?.dur_s??null)??i(e,"common.na"),d=N(n?.step_w??null)??i(e,"common.na");return{when:s,duration:l,step:d}}_tile(e,t,n,s){let{when:l,duration:d,step:p}=this._caption(e,t,n),u=t.trace?.max_w??null,m=i(e,"traces.tile_label",{when:l,duration:d,step:p,peak:`${u??i(e,"common.na")} W`}),v=t.state==="ok"&&t.trace!==null,w=t.trace!==null&&t.trace.gaps>0,x=t.dur_s??n?.dur_s??null,C=t.start_ms===this.pendingStart;return o`
      <figure class="tile">
        ${v&&t.trace?o`<pg-trace-chart
              .trace=${t.trace}
              .spanMs=${s.spanMs}
              .maxW=${s.maxW}
              .fallMs=${x===null?null:x*1e3}
              .ariaLabel=${m}
            ></pg-trace-chart>`:o`<svg class="aged" width="100%" height="96" role="img" aria-label=${m}>
              <rect
                x="1"
                y="1"
                width="98%"
                height="94"
                fill="none"
                stroke="var(--pg-control-border)"
                stroke-width="1"
                stroke-dasharray="4 4"
              ></rect>
            </svg>`}
        <figcaption class="cap pg-label">
          <span class="when">${l}</span>
          <span class="meta">${d} · ${p}</span>
          ${w?o`<span class="gaps">${i(e,"traces.gaps")}</span>`:c}
          ${v?c:o`<span class="gaps">${i(e,"traces.aged_tile")}</span>`}
        </figcaption>
        <pg-button
          class="footer"
          variant="text"
          focus="inset"
          data-tile=${t.start_ms}
          .label=${C?i(e,"occ.dismiss_pending"):i(e,"occ.dismiss")}
          .ariaLabel=${i(e,"occ.dismiss_aria",{when:l})}
          .disabled=${this.disabled===!0||C}
          @click=${()=>this._dismiss(t,n)}
        ></pg-button>
      </figure>
    `}_dismiss(e,t){this.disabled!==!0&&this.dispatchEvent(new CustomEvent("pg-occurrence-dismiss",{detail:{start_ms:e.start_ms,plug_labelled:t?.plug_labelled===!0,when_ms:e.start_ms,origin:"tile"},bubbles:!0,composed:!0}))}focusTile(e){let t=this.renderRoot.querySelector(`pg-button[data-tile="${e}"]`);(t?.shadowRoot?.querySelector("button")??t)?.focus()}focusHeading(){this.renderRoot.querySelector("h3")?.focus()}_header(e){return o`
      <h3 class="pg-heading" tabindex="-1">${i(e,"traces.heading")}</h3>
      <p class="intro pg-body">${i(e,"traces.intro")}</p>
    `}_loadButton(e,t){return o`<pg-button
      variant="outlined"
      .label=${i(e,"traces.load")}
      .disabled=${t}
      @click=${this._onLoad}
    ></pg-button>`}_initial(e,t){return o`${this._header(e)}
      <div class="actions">${this._loadButton(e,t)}</div>`}_placeholders(){let e=Array.from({length:Hi},()=>o`<div class="placeholder" aria-hidden="true"></div>`);return o`<div class="grid" aria-busy="true">
      <span class="visually-hidden">${i(this.lang??"en","common.loading")}</span>
      ${e}
    </div>`}_populated(e,t,n,s,l){let d=n.filter(b=>b.state==="ok"&&b.trace!==null),p=n.length>0&&d.length===0,u=this._domain(d),m=t.status==="loading"||t.status==="loading_more",v=i(e,"traces.shown",{shown:n.length,total:l}),w=di(l,n.length);if(p)return o`${this._header(e)}
        <p class="note pg-body">${i(e,"traces.aged_all")}</p>
        <div class="actions">
          <pg-button
            variant="text"
            .label=${i(e,"traces.hide")}
            .disabled=${this.disabled===!0}
            @click=${this._onHide}
          ></pg-button>
        </div>`;let x=new Map;for(let b of s)typeof b.start_ms=="number"&&x.set(b.start_ms,b);let C=[{value:"multiples",label:i(e,"traces.view_multiples")},{value:"overlay",label:i(e,"traces.view_overlay")}],A=i(e,"traces.overlay_label",{n:d.length,peak:u.maxW}),K=i(e,"traces.scale",{x:z(u.spanMs/1e3)??i(e,"common.na"),y:u.maxW}),D=[...d].reverse();return o`${this._header(e)}
      ${t.status==="error"?o`<p class="note pg-body">${i(e,"traces.error")}</p>
            <pg-button
              variant="text"
              .label=${i(e,"error.retry")}
              .disabled=${this.disabled===!0}
              @click=${this._onRetry}
            ></pg-button>`:c}
      <div class="view" aria-busy=${m?"true":c}>
        <pg-segmented
          .options=${C}
          .value=${t.view}
          .ariaLabel=${i(e,"traces.heading")}
          .disabled=${this.disabled===!0}
          @pg-change=${this._onView}
        ></pg-segmented>
      </div>
      <p class="shown pg-label">${v}</p>
      ${t.view==="multiples"?o`<p class="scale pg-label">${K}</p>
            <div class="grid">
              ${n.map(b=>this._tile(e,b,x.get(b.start_ms),u))}
            </div>`:o`<div class="grid">
            <pg-trace-chart
              mode="overlay"
              .traces=${D}
              .spanMs=${u.spanMs}
              .maxW=${u.maxW}
              .lang=${e}
              .ariaLabel=${A}
            ></pg-trace-chart>
          </div>
          <p class="note pg-label">${i(e,"traces.overlay_dismiss_hint")}</p>`}
      <div class="actions">
        ${w>0?o`<pg-button
              variant="outlined"
              .label=${t.status==="loading_more"?i(e,"traces.loading_more"):k(e,"traces.more",w)}
              .disabled=${this.disabled===!0||t.status==="loading_more"}
              @click=${this._onMore}
            ></pg-button>`:o`<span class="note pg-label">${k(e,"traces.all",l)}</span>`}
        <pg-button
          variant="text"
          .label=${i(e,"traces.hide")}
          .disabled=${this.disabled===!0}
          @click=${this._onHide}
        ></pg-button>
      </div>
      ${this._dismissedCount()>0?o`<p class="note pg-label">
            ${k(e,"traces.dismissed_note",this._dismissedCount())}
          </p>`:c}`}render(){let e=this.lang??"en",t=this.disabled===!0;if(!this._ready())return o`${this._header(e)}
        <div class="actions">${this._loadButton(e,!0)}</div>
        <p class="note pg-label">${i(e,"traces.need_evidence")}</p>`;let n=this._occurrences(),s=this._starts(),l=this._dismissedCount();if(s.length===0)return l>0?o`${this._header(e)}
          <div class="actions">${this._loadButton(e,!0)}</div>
          <p class="note pg-body">${i(e,"traces.all_dismissed")}</p>
          <p class="note pg-label">
            ${k(e,"traces.dismissed_note",l)}
          </p>`:o`${this._header(e)}
        <div class="actions">${this._loadButton(e,!0)}</div>
        <p class="note pg-body">${i(e,"traces.none")}</p>`;let d=this._state,p=this._orderedRuns(d);return d.status==="idle"||d.collapsed&&d.runs.size>0?this._initial(e,t):d.status==="loading"&&p.length===0?o`${this._header(e)}${this._placeholders()}`:d.status==="error"&&p.length===0?o`${this._header(e)}
        <p class="note pg-body">${i(e,"traces.error")}</p>
        <pg-button
          variant="text"
          .label=${i(e,"error.retry")}
          .disabled=${t}
          @click=${this._onRetry}
        ></pg-button>`:p.length===0?l>0?o`${this._header(e)}
          <div class="actions">${this._loadButton(e,t)}</div>
          <p class="note pg-body">${i(e,"traces.no_loaded_runs")}</p>
          <p class="note pg-label">
            ${k(e,"traces.dismissed_note",l)}
          </p>`:o`${this._header(e)}
        <div class="actions">${this._loadButton(e,t)}</div>
        <p class="note pg-body">${i(e,"traces.none")}</p>`:this._populated(e,d,p,n,s.length)}};customElements.get("pg-traces")||customElements.define("pg-traces",Yt);var Jt=class extends f{static{this.properties={lang:{type:String},row:{attribute:!1},evidence:{attribute:!1},tz:{type:String},checking:{type:Boolean},visibleCount:{type:Number},mergeTargets:{attribute:!1},disabled:{type:Boolean},pendingStart:{type:Number},pendingRestoreId:{type:String},offline:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .cards {
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      .name {
        margin: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
      }

      .figures {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      /* The S30 outcome notice: neutral, between the chips and the figures. */
      .outcome {
        margin-top: 8px;
      }

      .outcome-title,
      .outcome-reason,
      .outcome-meta {
        display: block;
        overflow-wrap: anywhere;
      }

      .outcome-title {
        font-weight: 500;
        unicode-bidi: isolate;
      }

      .outcome-reason {
        margin-top: 4px;
      }

      .outcome-meta {
        margin-top: 4px;
        color: var(--pg-text-2);
        font-variant-numeric: tabular-nums;
      }

      .preview-note {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .actions {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(144px, 1fr));
        gap: 8px;
        margin-top: 16px;
      }

      .actions pg-button {
        min-width: 0;
      }

      /* Confirm spans the full row below 600 px container width (UI-SPEC E2). */
      @container (max-width: 599px) {
        .actions .confirm {
          grid-column: 1 / -1;
        }
      }
    `]}refreshTraces(){this.renderRoot.querySelector("pg-traces")?.refresh?.()}_tracesEl(){return this.renderRoot.querySelector("pg-traces")}focusTile(r){this._tracesEl()?.focusTile(r)}focusTracesHeading(){this._tracesEl()?.focusHeading()}focusAction(r){let e=this.renderRoot.querySelector(`pg-button[data-action="${r}"]`);if(!e)return;(e.shadowRoot?.querySelector("button")??e).focus()}_evidenceEl(){return this.renderRoot.querySelector("pg-evidence")}focusRun(r){this._evidenceEl()?.focusRun(r)}focusHeading(){this._evidenceEl()?.focusHeading()}focusRestore(r){this._evidenceEl()?.focusRestore(r)}focusDisclosure(){this._evidenceEl()?.focusDisclosure()}_emitAction(r){this.dispatchEvent(new CustomEvent("pg-action",{detail:r,bubbles:!0,composed:!0}))}_chips(r){let e=this.row,t=[];if((e.status==="preview"||e.status==="capture_preview")&&t.push(o`<pg-chip preview .label=${i(r,"chip.preview")}></pg-chip>`),e.status==="capture_preview"&&t.push(o`<pg-chip .label=${i(r,"chip.capture")}></pg-chip>`),e.overlaps!==null){let n=e.overlaps.device?i(r,"chip.overlaps",{device:e.overlaps.device}):i(r,"chip.overlaps_unknown");t.push(o`<pg-chip .label=${n}></pg-chip>`)}return e.similar_dismissed&&t.push(o`<pg-chip .label=${i(r,"chip.similar_dismissed")}></pg-chip>`),e.aliases_count>0&&t.push(o`<pg-chip .label=${i(r,"chip.merged",{n:e.aliases_count})}></pg-chip>`),e.plug_session_active&&t.push(o`<pg-chip .label=${i(r,"chip.plug_session")}></pg-chip>`),t}_figures(r){let e=i(r,"common.na"),t=this.row;if(t.status==="capture_preview")return t.examples===null?e:k(r,"detail.examples",t.examples);let n=re(r,t.share_train)??e;return t.status==="validated"?i(r,"detail.share_validated",{train:n,val:re(r,t.share_val)??e}):i(r,"detail.share_preview",{train:n})}_outcome(r){let e=this.row.merge_outcome;if(e==null)return c;let t=i(r,"common.na"),n=e.target_name?i(r,"mrg.out.title",{device:e.target_name}):i(r,"mrg.out.title_noname"),s=i(r,Ri(e.reason),{code:e.reason??t}),l=S(e.at_ms,this.tz,r)??t,p=e.reason==="gate_failed"||e.reason==="ab_failed"||e.reason==="retention_failed"?`${l} · ${i(r,"mrg.out.scores",{current:E(r,e.current_S,4)??t,new:E(r,e.new_S,4)??t})}`:l;return o`<pg-notice class="outcome">
      <span class="outcome-title pg-body">${n}</span>
      <span class="outcome-reason pg-body">${s}</span>
      <span class="outcome-meta pg-label">${p}</span>
    </pg-notice>`}render(){if(!this.row)return c;let r=this.lang??"en",e=this._chips(r),t=this.row.status!=="validated";return o`
      <div class="cards">
        <section class="card">
          <h2 class="name pg-display">
            ${this.row.name??i(r,"candidate.unnamed")}
          </h2>
          ${e.length?o`<div class="chips">${e}</div>`:c}
          ${this._outcome(r)}
          <p class="figures pg-body">${this._figures(r)}</p>
          ${t?o`<p class="preview-note pg-label">
                ${i(r,"detail.preview_note")}
              </p>`:c}
          <div class="actions">
            ${this.row.confirmable?o`<pg-button
                  class="confirm"
                  data-action="confirm"
                  variant="filled"
                  .label=${i(r,"action.confirm")}
                  .disabled=${this.disabled}
                  @click=${()=>this._emitAction("confirm")}
                ></pg-button>`:c}
            <pg-button
              data-action="rename"
              variant="outlined"
              .label=${i(r,"action.rename")}
              .disabled=${this.disabled}
              @click=${()=>this._emitAction("rename")}
            ></pg-button>
            ${Gn(this.visibleCount??0)?o`<pg-button
                  data-action="merge"
                  variant="outlined"
                  .label=${i(r,"action.merge")}
                  .disabled=${this.disabled}
                  @click=${()=>this._emitAction("merge")}
                ></pg-button>`:c}
            ${this.row.kind==="switched"&&(this.mergeTargets??[]).length>0?o`<pg-button
                  data-action="merge-device"
                  variant="outlined"
                  .label=${i(r,"action.merge_device")}
                  .disabled=${this.disabled}
                  @click=${()=>this._emitAction("merge-device")}
                ></pg-button>`:c}
            <pg-button
              data-action="compare"
              variant="outlined"
              .label=${i(r,"action.compare")}
              .disabled=${this.disabled}
              @click=${()=>this._emitAction("compare")}
            ></pg-button>
            <pg-button
              data-action="dismiss"
              variant="outlined"
              .label=${i(r,"action.dismiss")}
              .disabled=${this.disabled}
              @click=${()=>this._emitAction("dismiss")}
            ></pg-button>
          </div>
        </section>
        <section class="card">
          <pg-traces
            .lang=${r}
            .tz=${this.tz}
            .kind=${"candidate"}
            .id=${this.row.signature_id}
            .evidence=${this.evidence}
            .disabled=${this.disabled}
            .pendingStart=${this.pendingStart}
          ></pg-traces>
        </section>
        <section class="card">
          <pg-evidence
            .lang=${r}
            .tz=${this.tz}
            .evidence=${this.evidence}
            .checking=${this.checking}
            .targetKey=${"candidate:"+this.row.signature_id}
            .pendingStart=${this.pendingStart}
            .pendingRestoreId=${this.pendingRestoreId}
            .offline=${this.offline}
          ></pg-evidence>
        </section>
      </div>
    `}};customElements.get("pg-candidate-detail")||customElements.define("pg-candidate-detail",Jt);var Qt=class a extends f{constructor(){super(...arguments);this._chartWidth=0;this._ro=null;this._observed=null;this._bandPatternId=`pg-band-${a._bandSeq+=1}`}static{this.properties={lang:{type:String},tz:{type:String},a:{attribute:!1},b:{attribute:!1},diff:{attribute:!1},stepComparable:{type:Boolean},loading:{type:Boolean},error:{type:String},disabled:{type:Boolean}}}static{this._bandSeq=0}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure()))}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null,this._observed=null}updated(){let e=this.renderRoot.querySelector("figure.chart");e&&this._ro&&e!==this._observed&&(this._ro.disconnect(),this._ro.observe(e),this._observed=e),this._measure()}_measure(){let e=this.renderRoot.querySelector("figure.chart"),t=e?Math.round(e.getBoundingClientRect().width):0;t!==this._chartWidth&&(this._chartWidth=t,this.requestUpdate())}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .cards {
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      .heading {
        margin: 0 0 16px;
      }

      .sides {
        display: grid;
        grid-template-columns: 1fr;
        gap: 16px;
      }

      @container (min-width: 540px) {
        .sides {
          grid-template-columns: 1fr 1fr;
        }
      }

      .side {
        display: flex;
        flex-direction: column;
        gap: 8px;
        min-width: 0;
      }

      .side-head {
        display: flex;
        align-items: center;
        gap: 8px;
        min-width: 0;
      }

      .badge {
        flex: 0 0 auto;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 24px;
        height: 24px;
        box-sizing: border-box;
        border: 1px solid var(--pg-control-border);
        border-radius: 8px;
        background: var(--pg-chip);
        color: var(--pg-text);
      }

      .side-name {
        margin: 0;
        min-width: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }

      .state-line {
        margin: 0;
        color: var(--pg-text-2);
      }

      .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 16px;
      }

      .note {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .m-row,
      .p-row {
        display: grid;
        grid-template-columns: 1.6fr 1fr 1fr 1fr;
        gap: 8px;
        padding: 8px 0;
        border-bottom: 1px solid var(--pg-divider);
        align-items: center;
        overflow-wrap: anywhere;
      }

      .p-row {
        grid-template-columns: 1.6fr 1fr 1fr;
      }

      .thead,
      .phead {
        color: var(--pg-text-2);
      }

      .num {
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      .tag {
        display: none;
        font-weight: 500;
      }

      @container (max-width: 539px) {
        .thead {
          position: absolute;
          width: 1px;
          height: 1px;
          margin: -1px;
          padding: 0;
          border: 0;
          clip: rect(0 0 0 0);
          clip-path: inset(50%);
          overflow: hidden;
          white-space: nowrap;
        }

        .m-row,
        .p-row {
          grid-template-columns: 1fr;
          gap: 2px;
          padding: 12px 0;
        }

        .tag {
          display: inline;
          margin-inline-end: 8px;
        }

        .m-name {
          margin-bottom: 4px;
        }
      }

      .pattern-heading {
        margin: 24px 0 8px;
      }

      .step-note {
        margin: 0;
        color: var(--pg-text-2);
      }

      .block-chart {
        height: 200px;
        border-radius: 8px;
        background: var(--pg-chip);
      }

      .legend {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .band-legend {
        margin-top: 4px;
      }

      .legend-item {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        min-width: 0;
        overflow-wrap: anywhere;
      }

      .legend-note {
        color: var(--pg-text-2);
      }

      .swatch {
        display: block;
        flex: 0 0 auto;
      }

      .sample-a {
        stroke: var(--pg-chart-a);
        stroke-width: 2;
      }

      .sample-b {
        stroke: var(--pg-text);
        stroke-width: 2;
        stroke-dasharray: 8 4;
      }

      .band-swatch {
        display: inline-block;
        width: 16px;
        height: 16px;
        box-sizing: border-box;
      }

      .band-swatch-a {
        background: var(--pg-chart-a);
        opacity: var(--pg-chart-band-opacity);
      }

      .band-swatch-b {
        border: 1px dashed var(--pg-chart-hatch);
        background-image: repeating-linear-gradient(
          45deg,
          var(--pg-chart-hatch) 0,
          var(--pg-chart-hatch) 1px,
          transparent 1px,
          transparent 5px
        );
      }

      figure.chart {
        margin: 0;
        display: block;
      }

      figure.chart svg {
        display: block;
        width: 100%;
        /* The y unit sits 4 px above the plot top, slightly above the viewBox. */
        overflow: visible;
      }

      .gridline {
        stroke: var(--pg-chart-grid);
        stroke-width: 1;
      }

      .axis,
      .tick {
        stroke: var(--pg-chart-axis);
        stroke-width: 1;
      }

      .hatch-line {
        stroke: var(--pg-chart-hatch);
        stroke-width: 1;
      }

      .band-a {
        fill: var(--pg-chart-a);
        fill-opacity: var(--pg-chart-band-opacity);
        stroke: none;
      }

      .band-b {
        stroke: var(--pg-chart-hatch);
        stroke-width: 1;
        stroke-dasharray: 4 4;
      }

      .line-a {
        fill: none;
        stroke: var(--pg-chart-a);
        stroke-width: 2;
        stroke-linejoin: round;
        stroke-linecap: butt;
      }

      .line-b {
        fill: none;
        stroke: var(--pg-text);
        stroke-width: 2;
        stroke-dasharray: 8 4;
        stroke-linejoin: round;
        stroke-linecap: butt;
      }

      figure.chart text {
        fill: var(--pg-chart-label);
        font-size: 12px;
      }

      figcaption {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        margin-top: 4px;
      }

      .axis-caption,
      .aligned {
        color: var(--pg-chart-label);
      }

      @media (forced-colors: active) {
        .band-a,
        .band-b {
          display: none;
        }

        .line-a {
          stroke: Highlight;
        }

        .line-b {
          stroke: CanvasText;
        }
      }

      .chip-rows {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .chip-row {
        height: 24px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .error-block {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
        color: var(--pg-text);
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        clip: rect(0 0 0 0);
        clip-path: inset(50%);
        overflow: hidden;
        white-space: nowrap;
      }
    `]}_emit(e){this.dispatchEvent(new CustomEvent(e,{bubbles:!0,composed:!0}))}_name(e){let t=this.lang??"en";return e?.name??i(t,"candidate.unnamed")}_stateKey(e){return e===null?null:e.state==="none"?"compare.state_none":e.state==="pending"?"compare.state_pending":e.state==="failed"?"compare.state_failed":null}_sideBox(e,t,n){let s=this._name(n),l=this._stateKey(n);return o`
      <div class="side">
        <div class="side-head">
          <span class="badge pg-label" aria-hidden="true">${t}</span>
          <h4 class="side-name pg-heading">${s}</h4>
        </div>
        <div class="chips">
          <pg-chip
            .label=${i(e,n?.kind==="device"?"compare.kind_device":"compare.kind_candidate")}
          ></pg-chip>
          <pg-chip
            .label=${i(e,n?.type==="program"?"kind.program":"kind.switched")}
          ></pg-chip>
        </div>
        ${l?o`<p class="state-line pg-body">
              ${i(e,l,{name:s})}
              ${n?.state==="pending"?o`<pg-button
                    variant="text"
                    .label=${i(e,"evidence.pending_action")}
                    .disabled=${this.disabled}
                    @click=${()=>this._emit("pg-reread")}
                  ></pg-button>`:c}
            </p>`:c}
      </div>
    `}_headerCard(e){return o`
      <section class="card">
        <h3 class="heading pg-heading">${i(e,"compare.heading")}</h3>
        <div class="sides">
          ${this._sideBox(e,"A",this.a)}
          ${this._sideBox(e,"B",this.b)}
        </div>
        <div class="actions">
          <pg-button
            variant="outlined"
            .label=${i(e,"compare.change")}
            .disabled=${this.disabled}
            @click=${()=>this._emit("pg-change")}
          ></pg-button>
          <pg-button
            variant="text"
            .label=${i(e,"compare.close")}
            @click=${()=>this._emit("pg-close")}
          ></pg-button>
        </div>
      </section>
    `}_magnitude(e,t){return t==="step_w"?n=>`${te(n)} W`:t==="dur_s"?n=>z(n):t==="wh_per_run"||t==="wh_per_day"?n=>H(e,n):t==="gap_s"?n=>De(n):n=>E(e,n,1)}_sideValue(e,t,n){let s=i(e,"common.na");if(n===null)return s;let l=n[t];return l==null?s:t==="step_w"?N(l)??s:t==="dur_s"?z(l)??s:t==="wh_per_run"||t==="wh_per_day"?H(e,l)??s:t==="gap_s"?De(l)??s:E(e,l,1)??s}_diffValue(e,t){let n=i(e,"common.na");if(t==="step_w"&&!this.stepComparable)return i(e,"compare.not_comparable");let s=this.diff?this.diff[t]:null;return s==null?n:Ue(e,s,this._magnitude(e,t))??n}_metrics(){return[{key:"step_w",label:"profile.step"},{key:"dur_s",label:"profile.duration"},{key:"wh_per_run",label:"profile.per_run"},{key:"wh_per_day",label:"profile.per_day"},{key:"runs_per_day",label:"compare.runs_per_day"},{key:"gap_s",label:"rhythm.gap"}]}_pattern(e,t){let n=i(e,"common.na");if(t===null)return{tod:n,weekdays:n};let s=t.tod===null?n:`${ce(t.tod.from_min)??n}–${ce(t.tod.to_min)??n}`,l=t.weekdays.length===0?n:Z(e,t.weekdays);return{tod:s,weekdays:l}}_diffCard(e){return o`
      <section class="card">
        <h3 class="heading pg-heading">${i(e,"compare.diff_heading")}</h3>
        <p class="note pg-label">${i(e,"compare.diff_note")}</p>
        <div role="table">
          <div class="m-row thead pg-term" role="row">
            <span role="columnheader">${i(e,"compare.col_metric")}</span>
            <span role="columnheader">A</span>
            <span role="columnheader">B</span>
            <span role="columnheader">${i(e,"compare.col_diff")}</span>
          </div>
          ${this._metrics().map(t=>{let n=o`
              <div class="m-row" role="row">
                <span class="m-name pg-term" role="rowheader"
                  >${i(e,t.label)}</span
                >
                <span class="m-a num pg-body" role="cell"
                  ><span class="tag" aria-hidden="true">A</span
                  >${this._sideValue(e,t.key,this.a)}</span
                >
                <span class="m-b num pg-body" role="cell"
                  ><span class="tag" aria-hidden="true">B</span
                  >${this._sideValue(e,t.key,this.b)}</span
                >
                <span class="m-diff num pg-body" role="cell"
                  ><span class="tag" aria-hidden="true"
                    >${i(e,"compare.col_diff")}</span
                  >${this._diffValue(e,t.key)}</span
                >
              </div>
            `;return t.key==="step_w"&&!this.stepComparable?o`${n}
                <p class="step-note pg-label">
                  ${i(e,"compare.step_note")}
                </p>`:n})}
        </div>
        <h4 class="pattern-heading pg-heading">
          ${i(e,"compare.pattern_heading")}
        </h4>
        <div role="table">
          <div class="p-row phead pg-term" role="row">
            <span role="columnheader">${i(e,"compare.col_metric")}</span>
            <span role="columnheader">A</span>
            <span role="columnheader">B</span>
          </div>
          ${this._patternRow(e,"rhythm.tod","tod")}
          ${this._patternRow(e,"rhythm.weekdays","weekdays")}
        </div>
      </section>
    `}_patternRow(e,t,n){return o`
      <div class="p-row" role="row">
        <span class="m-name pg-term" role="rowheader">${i(e,t)}</span>
        <span class="num pg-body" role="cell"
          ><span class="tag" aria-hidden="true">A</span
          >${this._pattern(e,this.a)[n]}</span
        >
        <span class="num pg-body" role="cell"
          ><span class="tag" aria-hidden="true">B</span
          >${this._pattern(e,this.b)[n]}</span
        >
      </div>
    `}_hasBand(e){return e!==null&&e.p10!==null&&e.p90!==null}_lineSample(e){return o`<svg
      class="swatch"
      width="24"
      height="8"
      aria-hidden="true"
      focusable="false"
    >
      <line
        x1="0"
        y1="4"
        x2="24"
        y2="4"
        class=${e==="A"?"sample-a":"sample-b"}
        vector-effect="non-scaling-stroke"
      ></line>
    </svg>`}_legendLine(e,t,n,s){let l=this._name(n),d,p;return s===null?(d="compare.no_trace",p={}):s.n<=1?(d="compare.legend.one",p={side:t,name:l}):(d="compare.legend.other",p={side:t,name:l,n:s.n}),o`<span class="legend-item pg-label">
      ${this._lineSample(t)} ${i(e,d,p)}
      ${s!==null&&s.p10===null?o`<span class="legend-note">${i(e,"compare.no_band")}</span>`:c}
    </span>`}_legend(e){let t=this.a?.trace??null,n=this.b?.trace??null,s=this._hasBand(t)||this._hasBand(n);return o`
      <div class="legend" role="list">
        ${this._legendLine(e,"A",this.a,t)}
        ${this._legendLine(e,"B",this.b,n)}
      </div>
      ${s?o`<div class="legend band-legend" role="list">
            <span class="legend-item pg-label">
              <span class="band-swatch band-swatch-a" aria-hidden="true"></span>
              ${i(e,"compare.band_note")}
            </span>
            <span class="legend-item pg-label">
              <span
                class="band-swatch band-swatch-b"
                aria-hidden="true"
              ></span>
            </span>
          </div>`:c}
    `}_medianPath(e,t,n){let s=e.median.map((l,d)=>l===null?null:{x:t(Lt(e,d)),y:n(l)});return ae(s)}_bandD(e,t,n){return ui(e.p10??[],e.p90??[],s=>t(pi(e,s)),n)}_chart(e){let t=this.a?.trace??null,n=this.b?.trace??null,s=Math.max(1,this._chartWidth),l=s>=540?240:200,d=Math.max(1,s-q.left-q.right),p=l-q.top-q.bottom,u=q.left,m=q.top,v=t?Tt(t):0,w=n?Tt(n):0,x=j(Math.max(v,w,1)*1.1),C=Math.max(Rt(t?.p90??t?.median??null)??0,Rt(n?.p90??n?.median??null)??0,1),A=j(C),K=s>=540?4:3,D=L=>u+L/x*d,b=L=>m+p-Math.min(1,Math.max(0,L/A))*p,B=ie(A,K),G=Fe(x,d);return o`
      <figure class="chart">
        <svg
          width=${s}
          height=${l}
          viewBox="0 0 ${s} ${l}"
          role="img"
          aria-label=${i(e,"compare.chart_label",{a:this._name(this.a),b:this._name(this.b)})}
        >
          <defs>
            <pattern
              id=${this._bandPatternId}
              width="8"
              height="8"
              patternUnits="userSpaceOnUse"
              patternTransform="rotate(45)"
            >
              <line
                x1="0"
                y1="0"
                x2="0"
                y2="8"
                class="hatch-line"
                vector-effect="non-scaling-stroke"
              ></line>
            </pattern>
          </defs>
          ${B.map(L=>y`<line
              class="gridline"
              x1=${u}
              y1=${b(L)}
              x2=${u+d}
              y2=${b(L)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${t&&this._hasBand(t)?y`<path class="band-a" d=${this._bandD(t,D,b)}></path>`:c}
          ${n&&this._hasBand(n)?y`<path
                class="band-b"
                fill=${`url(#${this._bandPatternId})`}
                d=${this._bandD(n,D,b)}
              ></path>`:c}
          ${t?y`<path
                class="line-a"
                d=${this._medianPath(t,D,b)}
                vector-effect="non-scaling-stroke"
              ></path>`:c}
          ${n?y`<path
                class="line-b"
                d=${this._medianPath(n,D,b)}
                vector-effect="non-scaling-stroke"
              ></path>`:c}
          <line class="axis" x1=${u} y1=${m} x2=${u} y2=${m+p} vector-effect="non-scaling-stroke"></line>
          <line class="axis" x1=${u} y1=${m+p} x2=${u+d} y2=${m+p} vector-effect="non-scaling-stroke"></line>
          <text x=${u-8} y=${m-6} text-anchor="end">${i(e,"chart.unit")}</text>
          ${B.map(L=>y`<text x=${u-8} y=${b(L)+4} text-anchor="end"
              >${E(e,L,A<10?1:0)}</text
            >`)}
          ${G.ticks.map(L=>y`<g>
              <line
                class="tick"
                x1=${D(L)}
                y1=${m+p}
                x2=${D(L)}
                y2=${m+p+4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${D(L)} y=${m+p+16} text-anchor="middle"
                >${Ze(L,G.unit,e)}</text
              >
            </g>`)}
        </svg>
        <figcaption>
          <span class="axis-caption pg-label">${i(e,"traces.axis_x")}</span>
          <span class="aligned pg-label">${i(e,"compare.aligned")}</span>
        </figcaption>
      </figure>
    `}_chartCard(e){return this.loading?o`<section class="card">
        <h3 class="heading pg-heading">${i(e,"compare.trace_heading")}</h3>
        <div class="block-chart" aria-hidden="true"></div>
      </section>`:o`
      <section class="card">
        <h3 class="heading pg-heading">${i(e,"compare.trace_heading")}</h3>
        ${this._legend(e)} ${this._chart(e)}
      </section>
    `}_loadingCard3(e){return o`<section class="card" aria-hidden="true">
      <h3 class="heading pg-heading">${i(e,"compare.diff_heading")}</h3>
      <div class="chip-rows">
        ${[0,1,2,3].map(()=>o`<div class="chip-row"></div>`)}
      </div>
    </section>`}_errorCard(e){return o`<section class="card">
      <div class="error-block">
        <p class="pg-body">${i(e,"compare.error")}</p>
        <pg-button
          variant="text"
          .label=${i(e,"error.retry")}
          .disabled=${this.disabled}
          @click=${()=>this._emit("pg-reread")}
        ></pg-button>
      </div>
    </section>`}render(){let e=this.lang??"en";return o`
      <div class="cards" aria-busy=${this.loading?"true":c}>
        ${this.loading?o`<span class="visually-hidden">${i(e,"common.loading")}</span>`:c}
        ${this._headerCard(e)}
        ${this.error!==null?this._errorCard(e):o`${this._chartCard(e)}
              ${this.loading?this._loadingCard3(e):this._diffCard(e)}`}
      </div>
    `}};customElements.get("pg-compare")||customElements.define("pg-compare",Qt);var er=class extends f{static{this.properties={lang:{type:String},tz:{type:String},drift:{attribute:!1}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .head {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin: 0 0 8px;
      }

      .heading {
        margin: 0;
      }

      .body {
        margin: 0;
        color: var(--pg-text);
      }

      .since {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `]}render(){let r=this.lang??"en",e=i(r,"common.na"),t=$i(this.drift);return o`
      <div class="head">
        <h3 class="heading pg-heading">${i(r,"drift.heading")}</h3>
        ${t.detected?o`<pg-chip .label=${i(r,t.chip)}></pg-chip>`:c}
      </div>
      ${t.detected?o`
            <p class="body pg-body">
              ${t.reasonKey==="drift.reason.unknown"?i(r,t.reasonKey,{code:t.reasonCode??e}):i(r,t.reasonKey)}
            </p>
            ${this.drift.since_ms!==null?o`<p class="since pg-label">
                  ${i(r,"drift.since",{date:Le(this.drift.since_ms,this.tz)??e})}
                </p>`:c}
          `:o`<p class="body pg-body">${i(r,t.bodyKey)}</p>`}
    `}};customElements.get("pg-drift")||customElements.define("pg-drift",er);var tr=class extends f{constructor(){super(...arguments);this._onOpen=()=>{this._undoable()&&this.dispatchEvent(new CustomEvent("pg-merge-undo-open",{bubbles:!0,composed:!0}))}}static{this.properties={lang:{type:String},tz:{type:String},undo:{attribute:!1},offline:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      .heading {
        margin: 0;
      }

      .body {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      .names {
        list-style: none;
        margin: 8px 0 0;
        padding: 0;
      }

      .names li {
        padding: 4px 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .hint {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .actions {
        margin-top: 16px;
      }

      /* Undo merge… is auto width and left-aligned; it is full width below 600
         container width (S29 long text), like Accept on the proposal card. */
      .actions pg-button {
        display: block;
        width: fit-content;
        max-width: 100%;
      }

      @container (max-width: 599px) {
        .actions pg-button {
          width: 100%;
        }
      }
    `]}_undoable(){return this.undo!==null&&this.undo.state==="available"&&typeof this.undo.expect_v=="number"&&!this.offline}render(){let e=this.undo;if(e===null)return c;let t=this.lang??"en",n=i(t,"common.na"),s=e.merged_names??[],l=S(e.accepted_at_ms,this.tz,t)??n,d=s.length>0?"mrg.undo.body":"mrg.undo.body_nonames",p=e.state==="blocked_newer";return o`<section class="card">
      <h3 class="heading pg-heading">${i(t,"mrg.undo.heading")}</h3>
      <p class="body pg-body">${i(t,d,{when:l})}</p>
      ${s.length>0?o`<ul class="names" aria-label=${i(t,"mrg.undo.list_label")}>
            ${s.map(u=>o`<li class="pg-body"
                >${u||i(t,"candidate.unnamed")}</li
              >`)}
          </ul>`:c}
      <p class="hint pg-label">${i(t,"mrg.undo.hint")}</p>
      <div class="actions">
        <pg-button
          variant="outlined"
          .label=${i(t,"mrg.undo.open")}
          .disabled=${!this._undoable()}
          .description=${p?i(t,"mrg.undo.blocked"):""}
          @click=${this._onOpen}
        ></pg-button>
      </div>
    </section>`}};customElements.get("pg-merge-applied-card")||customElements.define("pg-merge-applied-card",tr);var rr=class extends f{constructor(){super(...arguments);this._onCheck=()=>{this.dispatchEvent(new CustomEvent("pg-check",{bubbles:!0,composed:!0}))}}static{this.properties={lang:{type:String},names:{attribute:!1},disabled:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      .heading {
        margin: 0;
      }

      .body {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      .names {
        list-style: none;
        margin: 8px 0 0;
        padding: 0;
      }

      .names li {
        padding: 4px 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .hint {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .actions {
        margin-top: 16px;
      }
    `]}render(){let e=this.lang??"en",t=this.names??[];return o`<section class="card">
      <h3 class="heading pg-heading">${i(e,"mrg.pend.heading")}</h3>
      <p class="body pg-body">${i(e,"mrg.pend.body")}</p>
      ${t.length>0?o`<ul class="names" aria-label=${i(e,"mrg.pend.list_label")}>
            ${t.map(n=>o`<li class="pg-body"
                >${n||i(e,"candidate.unnamed")}</li
              >`)}
          </ul>`:c}
      <p class="hint pg-label">${i(e,"mrg.pend.outcome_hint")}</p>
      <div class="actions">
        <pg-button
          variant="text"
          .label=${i(e,"evidence.pending_action")}
          .disabled=${this.disabled}
          @click=${this._onCheck}
        ></pg-button>
      </div>
    </section>`}};customElements.get("pg-merge-pending-card")||customElements.define("pg-merge-pending-card",rr);function nr(a){return a===null||!Number.isFinite(a)?null:a}var ir=class extends f{static{this.properties={lang:{type:String},tz:{type:String},proposal:{attribute:!1},pending:{type:String},error:{type:String},offline:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      .head {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        margin: 0;
      }

      .heading {
        margin: 0;
      }

      .intro {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      .group {
        margin: 16px 0 0;
      }

      .scores {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 8px 0 0;
      }

      .scores > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      @container (min-width: 540px) {
        .scores {
          grid-template-columns: repeat(3, 1fr);
          gap: 16px;
        }

        .scores > div {
          display: block;
          min-width: 0;
        }

        .scores > div dd {
          margin-top: 4px;
        }
      }

      dt {
        color: var(--pg-text-2);
      }

      dd {
        margin: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      .basis {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .ev {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 8px 0 0;
      }

      .ev > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      @container (min-width: 600px) {
        .ev {
          grid-template-columns: 1fr 1fr;
        }
      }

      /* The S28 merge preview: a two-column dl at CW >= 600, term above value. */
      .preview {
        display: grid;
        grid-template-columns: 1fr;
        gap: 8px 16px;
        margin: 8px 0 0;
        min-width: 0;
      }

      .preview > div {
        min-width: 0;
      }

      .preview > div dd {
        margin-top: 4px;
      }

      @container (min-width: 600px) {
        .preview {
          grid-template-columns: 1fr 1fr;
        }
      }

      .cutoff-note,
      .mrg-checks {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      /* The two conditional merge notices: 8 px apart, 16 px below the name. */
      .merge-notices {
        display: flex;
        flex-direction: column;
        gap: 8px;
        margin-top: 16px;
      }

      .merge-notices pg-notice {
        margin-top: 0;
      }

      .notice {
        margin-top: 16px;
      }

      .hints {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .hints p {
        margin: 0;
      }

      .hints p + p {
        margin-top: 4px;
      }

      .alert {
        margin: 16px 0 0;
        /* UI-SPEC Color closes the danger list to the plug-confirm submit and
           the stale banners, so this typed error keeps its alert meaning via
           role="alert" and renders in normal text (UI-3). */
        color: var(--pg-text);
      }

      .actions {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(144px, 1fr));
        gap: 8px;
        margin-top: 16px;
      }

      .actions pg-button {
        min-width: 0;
      }

      /* Accept update spans the full row below 600 container width (S15, the
         Phase 10 Confirm rule). */
      @container (max-width: 599px) {
        .actions {
          grid-template-columns: 1fr;
        }
      }
    `]}_disabled(){return this.pending!=null||this.offline===!0}_emit(r){this.dispatchEvent(new CustomEvent(r,{bubbles:!0,composed:!0}))}_score(r,e){return E(r,e,4)??i(r,"common.na")}_change(r,e){return Ue(r,e,t=>E(r,t,4))??i(r,"common.na")}_cell(r,e){return o`<div>
      <dt class="pg-term">${r}</dt>
      <dd class="pg-heading">${e}</dd>
    </div>`}_head(r){let e=Ci(this.proposal.source),t=i(r,e,{code:this.proposal.source??i(r,"common.na")});return o`<div class="head">
      <h3 class="heading pg-heading">${i(r,"prop.heading")}</h3>
      <pg-chip .label=${t}></pg-chip>
    </div>`}_scoreGroup(r){let e=Ei(this.proposal),t=nr(e.active),n=nr(e.proposed),s=nr(e.change),l=i(r,"common.na"),d=Di(this.proposal.basis),p=i(r,d,{code:this.proposal.basis??l,days:this.proposal.holdout_days??l});return o`<div class="group">
      <h4 class="heading pg-heading">${i(r,"prop.score")}</h4>
      <dl class="scores">
        ${this._cell(i(r,"prop.active"),this._score(r,t))}
        ${this._cell(i(r,"prop.proposed"),this._score(r,n))}
        ${this._cell(i(r,"prop.change"),this._change(r,s))}
      </dl>
      <p class="basis pg-label">${p}</p>
    </div>`}_evRow(r,e,t){return o`<div>
      <dt class="pg-term">${e}</dt>
      <dd class="pg-body">${t??i(r,"common.na")}</dd>
    </div>`}_mergePreview(r){let e=this.proposal,t=i(r,"common.na"),n=[];if(typeof e.n_added_runs=="number"){let l=k(r,"prop.mrg.runs",e.n_added_runs),d=Li(r,e.added_first_ms,e.added_last_ms,this.tz);n.push(this._evRow(r,i(r,"prop.ev.added"),d===null?l:`${l} · ${d}`))}if(typeof e.n_already_counted=="number"&&n.push(this._evRow(r,i(r,"prop.mrg.dup"),k(r,"prop.mrg.runs",e.n_already_counted))),typeof e.kept_x=="number"||typeof e.kept_y=="number"){let l=typeof e.kept_x=="number"&&typeof e.kept_y=="number"?i(r,"prop.mrg.kept_value",{x:e.kept_x,y:e.kept_y}):t;n.push(this._evRow(r,i(r,"prop.mrg.kept"),l))}let s=typeof e.fit_cutoff_ms=="number";return s&&n.push(this._evRow(r,i(r,"prop.mrg.cutoff"),S(e.fit_cutoff_ms,this.tz,r))),n.length===0?c:o`<div class="group">
      <h4 class="heading pg-heading">${i(r,"prop.mrg.heading")}</h4>
      <dl class="preview">
        ${n}
      </dl>
      ${s?o`<p class="cutoff-note pg-label">
            ${i(r,"prop.mrg.cutoff_note",{days:e.holdout_days??t})}
          </p>`:c}
      <p class="mrg-checks pg-label">${i(r,"prop.mrg.checks")}</p>
    </div>`}_mergeNotices(r){let e=this.proposal,t=[];return e.plug_link_at_risk===!0&&t.push(o`<pg-notice .label=${i(r,"prop.mrg.plug_notice")}></pg-notice>`),e.multimodal===!0&&t.push(o`<pg-notice .label=${i(r,"prop.mrg.multimodal_notice")}></pg-notice>`),t.length?o`<div class="merge-notices">${t}</div>`:c}_evidenceGroup(r){let e=this.proposal,t=e.source==="merge",n=[this._evRow(r,i(r,"prop.ev.proposed_at"),S(e.proposed_at_ms,this.tz,r))];return t||n.push(this._evRow(r,i(r,"dev.val.cutoff"),S(e.trained_at_ms,this.tz,r))),e.source==="capture"&&n.push(this._evRow(r,i(r,"prop.ev.captures"),typeof e.capture_ids_n=="number"?String(e.capture_ids_n):null)),t&&Array.isArray(e.merged_names)&&e.merged_names.length>0&&n.push(this._evRow(r,i(r,"prop.ev.merged"),e.merged_names.join(", "))),o`<div class="group">
      <h4 class="heading pg-heading">${i(r,"prop.ev.heading")}</h4>
      <dl class="ev">
        ${n}
      </dl>
    </div>`}_actions(r){let e=this._disabled(),t=this.pending==="accept"?i(r,"prop.accept_pending"):i(r,"prop.accept"),n=this.pending==="discard"?i(r,"prop.discard_pending"):i(r,"prop.discard");return o`<div class="actions">
      <pg-button
        variant="filled"
        .label=${t}
        .disabled=${e}
        @click=${()=>this._emit("pg-proposal-accept")}
      ></pg-button>
      <pg-button
        variant="outlined"
        .label=${n}
        .disabled=${e}
        @click=${()=>this._emit("pg-proposal-discard")}
      ></pg-button>
    </div>`}render(){if(!this.proposal)return c;let r=this.lang??"en",e=this.proposal.source==="merge";return o`
      <section class="card">
        ${this._head(r)}
        <p class="intro pg-body">
          ${e?i(r,"prop.intro_merge"):i(r,"prop.intro")}
        </p>
        ${this._scoreGroup(r)}
        ${e?this._mergePreview(r):c}
        ${e?this._mergeNotices(r):c}
        ${this._evidenceGroup(r)}
        <pg-notice
          class="notice"
          .label=${i(r,"prop.validation_note")}
        ></pg-notice>
        <div class="hints pg-label">
          ${e?o`<p>${i(r,"prop.mrg.undo_hint")}</p>
                <p>${i(r,"prop.mrg.discard_hint")}</p>`:o`<p>${i(r,"prop.reversible")}</p>
                <p>${i(r,"prop.discard_hint")}</p>`}
        </div>
        ${this.error?o`<p class="alert pg-body" role="alert">
              ${i(r,"error.generic",{code:this.error})}
            </p>`:c}
        ${this._actions(r)}
      </section>
    `}};customElements.get("pg-proposal-card")||customElements.define("pg-proposal-card",ir);var ar=class extends f{static{this.properties={lang:{type:String},tz:{type:String},device:{attribute:!1},validation:{attribute:!1},drift:{attribute:!1},evidence:{attribute:!1},checking:{type:Boolean},disabled:{type:Boolean},proposal:{attribute:!1},proposalPending:{type:String},proposalError:{type:String},offline:{type:Boolean},pendingMerge:{attribute:!1},mergeUndo:{attribute:!1},pendingStart:{type:Number},pendingRestoreId:{type:String}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .cards {
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      .name {
        margin: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
      }

      .figures {
        margin: 8px 0 0;
        color: var(--pg-text);
      }

      .head {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        margin: 0 0 8px;
      }

      .heading {
        margin: 0;
      }

      .grid {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 0;
      }

      .grid > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      @container (min-width: 600px) {
        .grid {
          grid-template-columns: 1fr 1fr;
        }
      }

      dt {
        color: var(--pg-text-2);
      }

      dd {
        margin: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      .basis {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .split {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .actions {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(144px, 1fr));
        gap: 8px;
        margin-top: 16px;
      }

      .actions pg-button {
        min-width: 0;
      }
    `]}_pct(r,e){let t=i(r,"common.na"),n=E(r,e,1);return n===null?t:`${n} %`}_emitAction(r){this.dispatchEvent(new CustomEvent("pg-action",{detail:r,bubbles:!0,composed:!0}))}_emitMergeOpen(){this.dispatchEvent(new CustomEvent("pg-merge-open",{bubbles:!0,composed:!0}))}_chips(r){let e=[o`<pg-chip .label=${i(r,Je(this.device))}></pg-chip>`];return this.device.drift&&e.push(o`<pg-chip .label=${i(r,"dev.chip.drift")}></pg-chip>`),e.push(o`<pg-chip
        .label=${i(r,this.device.kind==="program"?"kind.program":"kind.switched")}
      ></pg-chip>`),e}_header(r){let e=i(r,"common.na"),t=this._chips(r),n=this.device.unvalidated?o`<p class="figures pg-body">${i(r,"dev.figure.unvalidated")}</p>`:o`<p class="figures pg-body">
          ${i(r,"dev.figure.validated",{pct:E(r,this.device.error_pct,1)??e})}
        </p>`;return o`
      <section class="card">
        <h2 class="name pg-display" tabindex="-1">
          ${this.device.name??i(r,"candidate.unnamed")}
        </h2>
        <div class="chips">${t}</div>
        ${n}
        <div class="actions">
          <pg-button
            data-action="compare"
            variant="outlined"
            .label=${i(r,"action.compare")}
            .disabled=${this.disabled}
            @click=${()=>this._emitAction("compare")}
          ></pg-button>
          ${this.device.kind==="program"?c:o`<pg-button
                data-action="merge-device"
                variant="outlined"
                .label=${i(r,"mrg.dev.open")}
                .disabled=${this.disabled}
                @click=${()=>this._emitMergeOpen()}
              ></pg-button>`}
        </div>
      </section>
    `}_validatedRow(r,e,t){return o`<div>
      <dt class="pg-term">${e}</dt>
      <dd class="pg-body">${t}</dd>
    </div>`}_excludedLine(r,e){return e>=1?o`<p class="excluded pg-label">${k(r,"val.excluded",e)}</p>`:c}_validationCard(r){let e=i(r,"common.na");if(this.device.unvalidated)return o`
        <section class="card">
          <div class="head">
            <h3 class="heading pg-heading">${i(r,"dev.val.heading")}</h3>
          </div>
          <h4 class="pg-heading">${i(r,"dev.val.unvalidated_heading")}</h4>
          <p class="body pg-body">${i(r,"dev.val.unvalidated_body")}</p>
          ${typeof this.device.split_pct=="number"?o`<p class="split pg-label">
                ${i(r,"dev.val.split",{pct:E(r,this.device.split_pct,1)??e})}
              </p>`:c}
          ${this._excludedLine(r,this.validation.excluded_n)}
        </section>
      `;let t=this.validation,n=this.device.via==="plug_session"?i(r,"dev.val.basis.plug_session",{from:S(t.session_from_ms,this.tz,r)??e,to:S(t.session_to_ms,this.tz,r)??e}):i(r,"dev.val.basis.class_holdout",{peers:t.peers??e,class:t.class??e}),s=this.device.via==="class_holdout"?o`
            ${this._validatedRow(r,i(r,"dev.val.nde"),E(r,t.nde,4)??e)}
            ${this._validatedRow(r,i(r,"dev.val.mae"),E(r,t.mae_w,1)===null?e:`${E(r,t.mae_w,1)} W`)}
            ${this._validatedRow(r,i(r,"dev.val.baseline"),E(r,t.baseline_nde,4)??e)}
            ${this._validatedRow(r,i(r,"dev.val.events"),t.n_events===null?e:String(t.n_events))}
            ${this._validatedRow(r,i(r,"dev.val.holdout"),F(t.holdout_start_ms,t.holdout_end_ms,this.tz,r)??e)}
            ${this._validatedRow(r,i(r,"dev.val.cutoff"),S(t.train_cutoff_ms,this.tz,r)??e)}
          `:c;return o`
      <section class="card">
        <div class="head">
          <h3 class="heading pg-heading">${i(r,"dev.val.heading")}</h3>
        </div>
        <dl class="grid">
          ${this._validatedRow(r,i(r,"dev.val.error"),this._pct(r,this.device.error_pct))}
          ${s}
        </dl>
        <p class="basis pg-label">${n}</p>
        ${this._excludedLine(r,t.excluded_n)}
      </section>
    `}focusName(){this.renderRoot.querySelector("h2.name")?.focus()}focusMergeOpen(){let r=this.renderRoot.querySelector('pg-button[data-action="merge-device"]');(r?.shadowRoot?.querySelector("button")??r)?.focus()}_evidenceEl(){return this.renderRoot.querySelector("pg-evidence")}_tracesEl(){return this.renderRoot.querySelector("pg-traces")}focusTile(r){this._tracesEl()?.focusTile(r)}focusTracesHeading(){this._tracesEl()?.focusHeading()}focusRun(r){this._evidenceEl()?.focusRun(r)}focusHeading(){this._evidenceEl()?.focusHeading()}focusRestore(r){this._evidenceEl()?.focusRestore(r)}focusDisclosure(){this._evidenceEl()?.focusDisclosure()}render(){if(!this.device)return c;let r=this.lang??"en";return o`
      <div class="cards">
        ${this._header(r)}
        ${this.proposal?o`<pg-proposal-card
              .lang=${r}
              .tz=${this.tz}
              .proposal=${this.proposal}
              .pending=${this.proposalPending}
              .error=${this.proposalError}
              .offline=${this.offline}
            ></pg-proposal-card>`:this.pendingMerge?o`<pg-merge-pending-card
                .lang=${r}
                .names=${this.pendingMerge.names}
                .disabled=${this.offline}
              ></pg-merge-pending-card>`:c}
        ${this.mergeUndo?o`<pg-merge-applied-card
              .lang=${r}
              .tz=${this.tz}
              .undo=${this.mergeUndo}
              .offline=${this.offline}
            ></pg-merge-applied-card>`:c}
        ${this._validationCard(r)}
        <section class="card">
          <pg-drift .lang=${r} .tz=${this.tz} .drift=${this.drift}></pg-drift>
        </section>
        <section class="card">
          <pg-traces
            .lang=${r}
            .tz=${this.tz}
            .kind=${"device"}
            .id=${this.device.uuid}
            .evidence=${this.evidence}
            .disabled=${this.disabled}
            .pendingStart=${this.pendingStart}
          ></pg-traces>
        </section>
        <section class="card">
          <pg-evidence
            .lang=${r}
            .tz=${this.tz}
            .evidence=${this.evidence}
            .checking=${this.checking}
            .targetKey=${"device:"+this.device.uuid}
            .pendingStart=${this.pendingStart}
            .pendingRestoreId=${this.pendingRestoreId}
            .offline=${this.offline}
          ></pg-evidence>
        </section>
      </div>
    `}};customElements.get("pg-device-detail")||customElements.define("pg-device-detail",ar);var sr=class extends f{static{this.properties={lang:{type:String},row:{attribute:!1},selected:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .row {
        position: relative;
        box-sizing: border-box;
        display: flex;
        flex-direction: column;
        gap: 4px;
        width: 100%;
        min-height: 64px;
        padding: 8px 16px;
        border: 1px solid transparent;
        border-radius: 8px;
        background: transparent;
        color: inherit;
        font-family: inherit;
        text-align: start;
        cursor: pointer;
      }

      .row:hover {
        background: var(--pg-hover);
      }

      .row.selected {
        background: var(--pg-selected);
      }

      .row.selected::before {
        content: "";
        position: absolute;
        inset-block: 0;
        inset-inline-start: 0;
        width: 4px;
        background: var(--pg-accent);
        border-start-start-radius: 8px;
        border-end-start-radius: 8px;
      }

      .row:focus-visible {
        outline-offset: -4px;
      }

      .name {
        display: -webkit-box;
        -webkit-line-clamp: 2;
        -webkit-box-orient: vertical;
        overflow: hidden;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        color: var(--pg-text-2);
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 4px;
      }
    `]}_meta(r){if(xi(this.row)==="dev.row.error"){let t=E(r,this.row.error_pct,1)??i(r,"common.na");return i(r,"dev.row.error",{pct:t})}return i(r,"dev.row.no_figure")}_chips(r){let e=[o`<pg-chip .label=${i(r,Je(this.row))}></pg-chip>`];return this.row.merge_pending&&!this.row.update_available&&e.unshift(o`<pg-chip .label=${i(r,"chip.merge_pending")}></pg-chip>`),this.row.update_available&&e.unshift(o`<pg-chip
          emphasis
          .label=${i(r,"chip.update_available")}
        ></pg-chip>`),this.row.drift&&e.push(o`<pg-chip .label=${i(r,"dev.chip.drift")}></pg-chip>`),e.push(o`<pg-chip
        .label=${i(r,this.row.kind==="program"?"kind.program":"kind.switched")}
      ></pg-chip>`),e}_onClick(){this.dispatchEvent(new CustomEvent("pg-select",{detail:this.row.uuid,bubbles:!0,composed:!0}))}render(){if(!this.row)return c;let r=this.lang??"en";return o`
      <button
        class="row ${this.selected?"selected":""}"
        type="button"
        aria-current=${this.selected?"true":c}
        @click=${this._onClick}
      >
        <span class="name pg-heading"
          >${this.row.name??i(r,"candidate.unnamed")}</span
        >
        <span class="meta pg-label">${this._meta(r)}</span>
        <span class="chips">${this._chips(r)}</span>
      </button>
    `}};customElements.get("pg-device-row")||customElements.define("pg-device-row",sr);var or=class extends f{static{this.properties={lang:{type:String},rows:{attribute:!1},total:{type:Number},selected:{type:String}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .heading {
        margin: 0 0 4px;
        color: var(--pg-text);
      }

      .note {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .rows {
        list-style: none;
        margin: 0;
        padding: 0;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }
    `]}focusRow(r){let t=Array.from(this.renderRoot.querySelectorAll("pg-device-row")).find(s=>s.row?.uuid===r);if(!t)return;(t.shadowRoot?.querySelector("button")??t).focus()}focusHeading(){this.renderRoot.querySelector(".heading")?.focus()}_onSelect(r){r.stopPropagation(),this.dispatchEvent(new CustomEvent("pg-select",{detail:r.detail,bubbles:!0,composed:!0}))}render(){let r=this.lang??"en",e=this.rows??[];return o`
      <h2 class="heading pg-heading" tabindex="-1">
        ${i(r,"dev.heading_count",{n:this.total??e.length})}
      </h2>
      <p class="note pg-label">${i(r,"dev.note")}</p>
      <ul class="rows" @pg-select=${this._onSelect}>
        ${e.map(t=>o`<li>
            <pg-device-row
              .lang=${r}
              .row=${t}
              .selected=${t.uuid===this.selected}
            ></pg-device-row>
          </li>`)}
      </ul>
    `}};customElements.get("pg-device-list")||customElements.define("pg-device-list",or);var Ra=["max_device_error_pct","min_events_pass","min_events_figure","min_usable_days","min_covered_holdout_days","class_min_passing","class_max_median_pct","class_max_peer_pct"],lr=class extends f{constructor(){super(...arguments);this._expanded=!1}static{this.properties={lang:{type:String},tz:{type:String},report:{attribute:!1},loading:{type:Boolean},error:{type:String},_expanded:{state:!0}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      .head {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        margin: 0 0 8px;
      }

      .heading {
        margin: 0;
      }

      .run-at {
        color: var(--pg-text-2);
      }

      /* The excluded-from-learning line (S22): Label --pg-text-2, matching the
         device-detail copy (review round 2, #20). */
      .excluded {
        color: var(--pg-text-2);
      }

      .chip-row {
        margin: 0 0 8px;
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        clip: rect(0 0 0 0);
        clip-path: inset(50%);
        overflow: hidden;
        white-space: nowrap;
      }

      .chip-block {
        height: 64px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .body {
        margin: 0;
        color: var(--pg-text);
      }

      .counts {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .toggle {
        min-height: 44px;
        margin-top: 8px;
        padding: 0 16px;
        border: 0;
        border-radius: 8px;
        background: transparent;
        color: var(--pg-accent);
        font: inherit;
        font-weight: 500;
        cursor: pointer;
        transition: background-color 120ms;
      }

      .toggle:hover {
        background: var(--pg-hover);
      }

      @media (prefers-reduced-motion: reduce) {
        .toggle {
          transition: none;
        }
      }

      .details {
        display: flex;
        flex-direction: column;
        gap: 24px;
        margin-top: 16px;
      }

      h4 {
        margin: 0 0 8px;
      }

      .table {
        font-variant-numeric: tabular-nums;
      }

      .rhead,
      .rrow,
      .sess-head,
      .sess-row {
        display: grid;
        gap: 8px;
        padding: 8px 0;
        border-bottom: 1px solid var(--pg-divider);
        align-items: center;
        overflow-wrap: anywhere;
      }

      .rhead,
      .rrow {
        grid-template-columns: 1.4fr 0.8fr 0.8fr 1fr 1fr 1fr;
      }

      .sess-head,
      .sess-row {
        grid-template-columns: 1.4fr 1.4fr 1fr 1fr;
      }

      .rhead,
      .sess-head {
        color: var(--pg-text-2);
      }

      .cell {
        min-width: 0;
      }

      @container (max-width: 539px) {
        .rhead,
        .sess-head {
          position: absolute;
          width: 1px;
          height: 1px;
          margin: -1px;
          padding: 0;
          border: 0;
          clip: rect(0 0 0 0);
          clip-path: inset(50%);
          overflow: hidden;
          white-space: nowrap;
        }

        .rrow,
        .sess-row {
          grid-template-columns: 1fr 1fr;
          gap: 4px 8px;
        }

        .first {
          grid-column: 1 / -1;
          font-weight: 500;
          color: var(--pg-text);
        }
      }

      .none {
        margin: 0;
        color: var(--pg-text-2);
      }

      dl.pairs {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 0;
      }

      @container (min-width: 600px) {
        dl.pairs {
          grid-template-columns: 1fr 1fr;
        }
      }

      dl.pairs > div {
        display: flex;
        justify-content: space-between;
        gap: 16px;
      }

      dt {
        color: var(--pg-text-2);
      }

      dd {
        margin: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }
    `]}_onToggle(){this._expanded=!this._expanded}_onRetry(){this.dispatchEvent(new CustomEvent("pg-report-retry",{bubbles:!0,composed:!0}))}willUpdate(e){e.has("report")&&(this._expanded=!1)}_na(e){return i(e,"common.na")}_pct(e,t){let n=E(e,t,1);return n===null?this._na(e):`${n} %`}_reason(e,t,n){let l=["no_shadow_set","grid_mismatch","event_types_mismatch","insufficient_data"].includes(t??"")?`report.reason.${t}`:"report.reason.unknown",d={code:t??this._na(e)};return l==="report.reason.insufficient_data"&&(d.min_usable_days=n?.min_usable_days??this._na(e),d.min_covered_holdout_days=n?.min_covered_holdout_days??this._na(e)),i(e,l,d)}_body(e,t){return t.state==="none"?o`<p class="body pg-body">${i(e,"report.none")}</p>`:t.state==="refused"?o`<p class="body pg-body">
        ${i(e,"report.refused",{reason:this._reason(e,t.reason,t.thresholds)})}
      </p>`:t.state==="not_passed"?o`<p class="body pg-body">
        ${i(e,"report.not_passed",{n:t.measured??this._na(e)})}
      </p>`:o`
      <p class="body pg-body">
        ${i(e,"report.passed",{n:t.measured??this._na(e),p:t.passed??this._na(e)})}
      </p>
      <p class="counts pg-label">
        ${i(e,"report.classes_passed",{p:t.classes_passed??0,n:t.classes.length})}
        ·
        ${i(e,"report.sessions_passed",{p:t.sessions_passed??0,n:t.sessions.length})}
      </p>
    `}_classRow(e,t){let n=this._na(e);return o`<div class="rrow pg-body" role="row">
      <span class="cell first" role="cell">${t.class||n}</span>
      <span class="cell" role="cell">${t.peers??n}</span>
      <span class="cell" role="cell">${t.passing??n}</span>
      <span class="cell" role="cell">${this._pct(e,t.median_error_pct)}</span>
      <span class="cell" role="cell">${this._pct(e,t.max_error_pct)}</span>
      <span class="cell" role="cell"
        >${i(e,t.passes?"report.result.pass":"report.result.fail")}</span
      >
    </div>`}_classes(e,t){return t.classes.length===0?o`<p class="none pg-body">${i(e,"report.classes_none")}</p>`:o`
      <div class="table" role="table">
        <div class="rhead pg-term" role="row">
          <span class="cell" role="columnheader">${i(e,"report.col.class")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.peers")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.passing")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.median")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.max")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.result")}</span>
        </div>
        ${t.classes.map(n=>this._classRow(e,n))}
      </div>
    `}_sessionReason(e,t){let s=["insufficient_data","model_error"].includes(t)?`report.session_reason.${t}`:"report.session_reason.unknown";return i(e,s,{code:t})}_sessionRow(e,t){let n=this._na(e),s=t.passes?i(e,"report.result.pass"):t.reason?this._sessionReason(e,t.reason):i(e,"report.result.fail");return o`<div class="sess-row pg-body" role="row">
      <span class="cell first" role="cell">${t.name??n}</span>
      <span class="cell" role="cell"
        >${F(t.window_start_ms,t.window_end_ms,this.tz,e)??n}</span
      >
      <span class="cell" role="cell">${this._pct(e,t.error_pct)}</span>
      <span class="cell" role="cell">${s}</span>
    </div>`}_sessions(e,t){return t.sessions.length===0?o`<p class="none pg-body">${i(e,"report.sessions_none")}</p>`:o`
      <div class="table" role="table">
        <div class="sess-head rhead pg-term" role="row">
          <span class="cell" role="columnheader">${i(e,"report.col.device")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.window")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.error")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.result")}</span>
        </div>
        ${t.sessions.map(n=>this._sessionRow(e,n))}
      </div>
    `}_thresholds(e,t){let n=this._na(e),s=t.thresholds??{};return o`<dl class="pairs">
      ${Ra.map(l=>{let d=s[l],p=d==null?n:l.includes("_pct")?this._pct(e,d):`${d}`;return o`<div>
          <dt class="pg-term">${i(e,`report.th.${l}`)}</dt>
          <dd class="pg-body">${p}</dd>
        </div>`})}
    </dl>`}_details(e,t){let n=this._na(e);return t.state==="refused"?o`
        <div class="details">
          <section>
            <h4 class="pg-heading">${i(e,"report.thresholds")}</h4>
            ${this._thresholds(e,t)}
          </section>
          ${t.holdout?o`<section>
                <h4 class="pg-heading">${i(e,"report.holdout")}</h4>
                <p class="pg-body">
                  ${F(t.holdout.start_ms,t.holdout.end_ms,this.tz,e)??n}
                </p>
              </section>`:c}
          ${t.train_cutoff_ms!==null?o`<section>
                <h4 class="pg-heading">${i(e,"report.cutoff")}</h4>
                <p class="pg-body">
                  ${S(t.train_cutoff_ms,this.tz,e)??n}
                </p>
              </section>`:c}
        </div>
      `:o`
      <div class="details">
        <section>
          <h4 class="pg-heading">${i(e,"report.classes")}</h4>
          ${this._classes(e,t)}
        </section>
        <section>
          <h4 class="pg-heading">${i(e,"report.sessions")}</h4>
          ${this._sessions(e,t)}
        </section>
        <section>
          <h4 class="pg-heading">${i(e,"report.thresholds")}</h4>
          ${this._thresholds(e,t)}
        </section>
        <section>
          <h4 class="pg-heading">${i(e,"report.holdout")}</h4>
          <p class="pg-body">
            ${t.holdout?F(t.holdout.start_ms,t.holdout.end_ms,this.tz,e):n}
          </p>
        </section>
        <section>
          <h4 class="pg-heading">${i(e,"report.cutoff")}</h4>
          <p class="pg-body">
            ${t.train_cutoff_ms!==null?S(t.train_cutoff_ms,this.tz,e)??n:n}
          </p>
        </section>
      </div>
    `}render(){let e=this.lang??"en",t;if(this.error!==null)t=o`
        <p class="body pg-body">${i(e,"error.load_body")}</p>
        <pg-button
          variant="text"
          .label=${i(e,"error.retry")}
          @click=${this._onRetry}
        ></pg-button>
      `;else if(this.loading&&this.report===null)t=o`
        <div aria-busy="true">
          <span class="visually-hidden">${i(e,"common.loading")}</span>
          <div class="chip-block" aria-hidden="true"></div>
        </div>
      `;else if(this.report!==null){let n=this.report,s=Si(n.state);t=o`
        <div class="chip-row">
          <pg-chip .label=${i(e,ki(n.state))}></pg-chip>
        </div>
        ${n.generated_ms!==null?o`<p class="run-at pg-label">
              ${i(e,"report.run_at",{when:S(n.generated_ms,this.tz,e)??this._na(e)})}
            </p>`:c}
        ${this._body(e,n)}
        ${n.excluded_total>=1?o`<p class="excluded pg-label">
              ${k(e,"val.excluded",n.excluded_total)}
            </p>`:c}
        ${s?o`<button
              class="toggle"
              type="button"
              aria-expanded=${this._expanded?"true":"false"}
              aria-controls="report-details"
              @click=${this._onToggle}
            >
              ${i(e,this._expanded?"report.hide":"report.show")}
            </button>`:c}
        ${s&&this._expanded?o`<div id="report-details" aria-busy=${this.loading?"true":c}>
              ${this._details(e,n)}
            </div>`:c}
      `}else t=o`<p class="body pg-body">${i(e,"report.none")}</p>`;return o`
      <section class="card" aria-busy=${this.loading?"true":c}>
        <h3 class="heading pg-heading">${i(e,"report.heading")}</h3>
        ${t}
      </section>
    `}};customElements.get("pg-validation-report")||customElements.define("pg-validation-report",lr);var dr=class extends f{constructor(){super(...arguments);this._onReportRetry=e=>{e.stopPropagation(),this.dispatchEvent(new CustomEvent("pg-report-retry",{bubbles:!0,composed:!0}))}}static{this.properties={lang:{type:String},tz:{type:String},wide:{type:Boolean},rows:{attribute:!1},loading:{type:Boolean},error:{type:String},selected:{type:String},detail:{attribute:!1},detailLoading:{type:Boolean},detailError:{type:String},report:{attribute:!1},reportLoading:{type:Boolean},reportError:{type:String},compare:{attribute:!1},checking:{type:Boolean},disabled:{type:Boolean},proposalPending:{type:String},proposalError:{type:String},offline:{type:Boolean},mergeUndo:{attribute:!1},pendingStart:{type:Number},pendingRestoreId:{type:String}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .two-pane {
        display: grid;
        grid-template-columns: 360px minmax(0, 1fr);
        gap: 24px;
        align-items: start;
      }

      .tab-body {
        margin-top: 32px;
      }

      .list-pane {
        position: sticky;
        top: 24px;
        max-height: calc(100dvh - 56px - 48px - 48px);
        overflow-y: auto;
      }

      .state {
        padding: 48px 0;
        text-align: center;
      }

      .state-body {
        max-width: 40em;
        margin: 8px auto 0;
        color: var(--pg-text-2);
      }

      .skeleton {
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .skeleton-row {
        height: 64px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .detail-placeholder {
        height: 64px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .detail-error {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
        color: var(--pg-text);
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        clip: rect(0 0 0 0);
        clip-path: inset(50%);
        overflow: hidden;
        white-space: nowrap;
      }
    `]}_onRetry(){this.dispatchEvent(new CustomEvent("pg-retry",{bubbles:!0,composed:!0}))}_onCheck(){this.dispatchEvent(new CustomEvent("pg-check",{bubbles:!0,composed:!0}))}_renderList(e,t){return o`<div class="list-pane" aria-busy=${t.busy?"true":c}>
      ${t.busy?o`<span class="visually-hidden">${i(e,"common.loading")}</span>`:c}
      <pg-device-list
        .lang=${e}
        .rows=${t.rows}
        .total=${t.rows.length}
        .selected=${this.selected}
      ></pg-device-list>
    </div>`}_renderLoading(e){return o`
      <section class="state" aria-busy="true">
        <span class="visually-hidden">${i(e,"common.loading")}</span>
        <div class="skeleton" aria-hidden="true">
          ${[0,1,2,3].map(()=>o`<div class="skeleton-row"></div>`)}
        </div>
      </section>
    `}_renderError(e){return o`
      <section class="state">
        <h2 class="pg-heading">${i(e,"dev.error_heading")}</h2>
        <p class="state-body pg-body">${i(e,"error.load_body")}</p>
        <pg-button
          variant="text"
          .label=${i(e,"error.retry")}
          @click=${this._onRetry}
        ></pg-button>
      </section>
    `}_renderNotLoaded(e){return o`
      <section class="state">
        <p class="state-body pg-body">${i(e,"error.not_loaded")}</p>
      </section>
    `}_renderForbidden(e){return o`
      <section class="state">
        <h2 class="pg-heading">${i(e,"forbidden.heading")}</h2>
        <p class="state-body pg-body">${i(e,"forbidden.body")}</p>
      </section>
    `}_renderEmpty(e){return o`
      <section class="state">
        <h2 class="pg-heading">${i(e,"dev.empty.heading")}</h2>
        <p class="state-body pg-body">${i(e,"dev.empty.body")}</p>
      </section>
    `}_renderDetail(e){return this.detail!==null&&this.detail.device.uuid===this.selected?o`<pg-device-detail
        .lang=${e}
        .tz=${this.tz}
        .device=${this.detail.device}
        .validation=${this.detail.validation}
        .drift=${this.detail.drift}
        .evidence=${this.detail.evidence}
        .checking=${this.checking}
        .disabled=${this.disabled}
        .proposal=${this.detail.proposal}
        .proposalPending=${this.proposalPending}
        .proposalError=${this.proposalError}
        .offline=${this.offline}
        .pendingMerge=${this.detail.pending_merge}
        .mergeUndo=${this.detail.merge_undo}
        .pendingStart=${this.pendingStart}
        .pendingRestoreId=${this.pendingRestoreId}
      ></pg-device-detail>`:this.detailLoading?o`
        <div aria-busy="true">
          <span class="visually-hidden">${i(e,"common.loading")}</span>
          <div class="detail-placeholder" aria-hidden="true"></div>
        </div>
      `:this.detailError!==null?o`
        <div class="detail-error">
          <p class="pg-body">${i(e,"error.generic",{code:this.detailError})}</p>
          <pg-button
            variant="text"
            .label=${i(e,"error.retry")}
            @click=${this._onCheck}
          ></pg-button>
        </div>
      `:o`<p class="pg-body">${i(e,"dev.detail_empty")}</p>`}_renderPopulated(e,t){let n=this.compare!==null?this._renderCompare(e):this._renderDetail(e);return this.wide?o`
        ${this._renderList(e,t)}
        <section class="detail-pane">${n}</section>
      `:this.compare!==null||this.selected!==null?o`<section class="detail-pane">${n}</section>`:this._renderList(e,t)}_renderCompare(e){let t=this.compare;return t===null?c:o`<pg-compare
      .lang=${e}
      .tz=${this.tz}
      .a=${t.a}
      .b=${t.b}
      .diff=${t.diff}
      .stepComparable=${t.stepComparable}
      .loading=${t.loading}
      .error=${t.error}
      .disabled=${this.disabled}
    ></pg-compare>`}render(){let e=this.lang??"en",t=Ie({rows:this.rows,loading:this.loading,error:this.error}),n;switch(t.kind){case"loading":n=this._renderLoading(e);break;case"error":n=this._renderError(e);break;case"not_loaded":n=this._renderNotLoaded(e);break;case"forbidden":n=this._renderForbidden(e);break;case"empty":n=this._renderEmpty(e);break;default:n=this._renderPopulated(e,t);break}return o`
      <pg-validation-report
        .lang=${e}
        .tz=${this.tz}
        .report=${this.report}
        .loading=${this.reportLoading}
        .error=${this.reportError}
        @pg-report-retry=${this._onReportRetry}
      ></pg-validation-report>
      <div class="tab-body ${t.kind==="populated"&&this.wide?"two-pane":""}">
        ${n}
      </div>
    `}};customElements.get("pg-devices-tab")||customElements.define("pg-devices-tab",dr);var ue=g`
  .field-row {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  input[type="text"],
  select,
  input[type="datetime-local"] {
    min-height: 44px;
    padding: 8px 12px;
    border: 1px solid var(--pg-control-border);
    border-radius: 8px;
    background: var(--pg-surface);
    color: var(--pg-text);
    font: inherit;
  }

  select {
    accent-color: var(--pg-accent);
  }

  /* After the base rule: equal specificity, so source order makes the danger
     border win on the server's name_invalid. */
  input[aria-invalid="true"],
  select[aria-invalid="true"] {
    border-color: var(--pg-danger);
  }

  .field-hint {
    color: var(--pg-text-2);
  }

  .field-error {
    color: var(--pg-danger);
  }
`;var cr=class extends f{static{this.properties={lang:{type:String},targets:{attribute:!1},loading:{type:Boolean},error:{type:String},target:{attribute:!1},name:{type:String},disabled:{type:Boolean},targetGone:{type:Boolean}}}static{this.styles=[_,ue,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        padding: 16px;
      }

      @container (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      h3 {
        margin: 0 0 16px;
      }

      label {
        display: block;
        margin-bottom: 8px;
        color: var(--pg-text);
      }

      select {
        width: 100%;
        box-sizing: border-box;
      }

      .hint {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .name-row {
        margin-top: 16px;
      }

      .alert {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
        margin: 0 0 12px;
        color: var(--pg-danger);
      }
    `]}_value(){let r=this.target;return r===null?"":r.kind==="new_device"?"new":`${r.kind}:${r.id}`}_emit(r){this.dispatchEvent(new CustomEvent("pg-target",{detail:r,bubbles:!0,composed:!0}))}_onSelect(r){let e=r.target.value;if(e===""){this._emit({target:null});return}if(e==="new"){this._emit({target:{kind:"new_device",id:"",name:""}});return}let t=e.indexOf(":"),n=e.slice(0,t),s=e.slice(t+1);(n==="candidate"||n==="device")&&this._emit({target:{kind:n,id:s,name:""}})}_onName(r){this._emit({name:r.target.value})}_onRetry(){this.dispatchEvent(new CustomEvent("pg-retry",{bubbles:!0,composed:!0}))}_renderTargets(r){let e=this.targets,t=e?.candidates??[],n=e?.devices??[],s=this._value();return o`<select
      id="cap-target"
      ?disabled=${this.disabled||this.loading}
      aria-invalid=${this.targetGone?"true":c}
      .value=${s}
      @change=${this._onSelect}
    >
      <option value="" disabled selected=${s===""?"":c}>
        ${this.loading?i(r,"common.loading"):i(r,"cap.target.choose")}
      </option>
      <option value="new">${i(r,"cap.target.new")}</option>
      ${t.length>0?o`<optgroup label=${i(r,"group.candidates")}>
            ${t.map(l=>o`<option value=${`candidate:${l.id}`}>
                ${l.name??i(r,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:c}
      ${n.length>0?o`<optgroup label=${i(r,"group.devices")}>
            ${n.map(l=>o`<option value=${`device:${l.id}`}>
                ${l.name??i(r,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:c}
    </select>`}render(){let r=this.lang??"en",e=this.target?.kind==="new_device";return o`<section class="card">
      <h3 class="pg-heading">${i(r,"cap.target.heading")}</h3>
      ${this.error!==null?o`<div class="alert" role="alert">
            <span class="pg-body"
              >${i(r,"error.generic",{code:this.error})}</span
            >
            <pg-button
              variant="text"
              .label=${i(r,"error.retry")}
              @click=${this._onRetry}
            ></pg-button>
          </div>`:c}
      <label class="pg-term" for="cap-target">${i(r,"cap.target.field")}</label>
      ${this._renderTargets(r)}
      ${this.targetGone?o`<p class="field-error pg-label" role="alert">
            ${i(r,"cap.err.target")}
          </p>`:c}
      <p class="hint pg-label">${i(r,"cap.target.hint")}</p>
      ${e?o`<div class="field-row name-row">
            <label class="pg-term" for="cap-name"
              >${i(r,"confirm.field")}</label
            >
            <input
              id="cap-name"
              type="text"
              .value=${this.name}
              ?disabled=${this.disabled}
              @input=${this._onName}
            />
          </div>`:c}
    </section>`}};customElements.get("pg-capture-target")||customElements.define("pg-capture-target",cr);var pr=class extends f{static{this.properties={lang:{type:String},tz:{type:String},state:{type:String},reasonCode:{type:String},open:{attribute:!1},maxOpenMin:{type:Number},pending:{type:String},disabled:{type:Boolean},canStart:{type:Boolean},errorText:{type:String}}}static{this.styles=[_,g`
      :host {
        display: block;
      }

      .card {
        box-sizing: border-box;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        padding: 16px;
      }

      h3 {
        margin: 0 0 16px;
      }

      .row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin-top: 16px;
      }

      .body {
        margin: 12px 0 0;
      }

      .alert {
        margin: 12px 0 0;
        color: var(--pg-danger);
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        clip: rect(0 0 0 0);
        clip-path: inset(50%);
        overflow: hidden;
        white-space: nowrap;
      }
    `]}_emit(r){this.dispatchEvent(new CustomEvent(r,{bubbles:!0,composed:!0}))}_stateLabel(r){switch(this.state){case"recording":return i(r,"cap.live.state.recording");case"resolving":return i(r,"cap.live.state.resolving");case"done":return i(r,"cap.live.state.done");case"failed":return i(r,"cap.live.state.failed");case"cancelled":return i(r,"cap.live.state.cancelled");case"interrupted":return i(r,"cap.live.state.interrupted");default:return null}}_startButton(r,e){let t=this.pending==="start"?i(r,"cap.start_pending"):e;return o`<pg-button
      variant="filled"
      .label=${t}
      .disabled=${this.disabled||this.pending!==null||!this.canStart}
      @click=${()=>this._emit("pg-start")}
    ></pg-button>`}_renderIdle(r){return o`
      <p class="body pg-body">${i(r,"cap.live.idle")}</p>
      <div class="row">${this._startButton(r,i(r,"cap.start"))}</div>
    `}_renderRecording(r){let e=M(this.open?.started_ms??null,this.tz),t=this.open?.target?.name??i(r,"candidate.unnamed"),n=this.pending==="stop"?i(r,"cap.stop_pending"):i(r,"cap.stop");return o`
      <p class="body pg-body">
        ${i(r,"cap.live.recording",{time:e??i(r,"common.na"),min:this.maxOpenMin})}
      </p>
      <p class="body pg-label">${i(r,"cap.live.target_for",{name:t})}</p>
      <div class="row">
        <pg-button
          variant="filled"
          .label=${n}
          .disabled=${this.disabled||this.pending!==null}
          @click=${()=>this._emit("pg-stop")}
        ></pg-button>
        <pg-button
          variant="text"
          .label=${i(r,"cap.cancel")}
          .disabled=${this.disabled||this.pending!==null}
          @click=${()=>this._emit("pg-cancel")}
        ></pg-button>
      </div>
    `}_renderResolving(r){return o`
      <p class="body pg-body">${i(r,"cap.live.settling")}</p>
      <div class="row">
        <pg-button
          variant="text"
          .label=${i(r,"evidence.pending_action")}
          .disabled=${this.disabled}
          @click=${()=>this._emit("pg-check")}
        ></pg-button>
      </div>
    `}_renderFailed(r){let e=Pn(this.reasonCode),t=i(r,e,{code:this.reasonCode??"unknown"});return o`
      <p class="body pg-body">${t}</p>
      <div class="row">${this._startButton(r,i(r,"cap.start"))}</div>
    `}render(){let r=this.lang??"en",e=this.state??"idle",t=this._stateLabel(r),n;return e==="recording"?n=this._renderRecording(r):e==="resolving"?n=this._renderResolving(r):e==="failed"||e==="cancelled"||e==="interrupted"?n=this._renderFailed(r):n=this._renderIdle(r),o`<section class="card">
      <h3 class="pg-heading">${i(r,"cap.live.heading")}</h3>
      ${t!==null?o`<pg-chip .label=${t}></pg-chip>`:c}
      ${n}
      ${this.errorText!==null?o`<p class="alert pg-body" role="alert">${this.errorText}</p>`:c}
      <p class="visually-hidden" role="status"></p>
    </section>`}};customElements.get("pg-live-capture")||customElements.define("pg-live-capture",pr);var Qe=300,ur=class extends f{static{this.properties={lang:{type:String},tz:{type:String},mode:{type:String},view:{attribute:!1},trace:{attribute:!1},traceLoading:{type:Boolean},wide:{type:Boolean},disabled:{type:Boolean},preview:{attribute:!1},previewLoading:{type:Boolean},stale:{type:Boolean},creating:{type:Boolean},createError:{type:String},saved:{attribute:!1},resnap:{type:Boolean},createReady:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        padding: 16px;
      }

      h3 {
        margin: 0 0 16px;
      }

      h3:focus,
      p.status:focus {
        outline: none;
      }

      .row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
      }

      .body {
        margin: 12px 0 0;
      }

      ul.flags {
        margin: 8px 0 0;
        padding-inline-start: 20px;
        color: var(--pg-text-2);
      }

      dl.values {
        display: grid;
        grid-template-columns: auto 1fr;
        gap: 4px 16px;
        margin: 16px 0 0;
      }

      @container (max-width: 539px) {
        dl.values {
          grid-template-columns: 1fr;
        }
      }

      dt {
        color: var(--pg-text-2);
      }

      dd {
        margin: 0;
      }

      .trace-box {
        box-sizing: border-box;
        display: flex;
        align-items: center;
        justify-content: center;
        min-height: 108px;
        margin-top: 16px;
        border-radius: 8px;
        background: var(--pg-chip);
        color: var(--pg-text-2);
      }

      .ph {
        border-radius: 8px;
        background: var(--pg-chip);
      }

      .ph.verdict {
        height: 24px;
        width: 40%;
      }

      .ph.dl {
        height: 96px;
        margin-top: 16px;
      }

      .ph.chart {
        height: 160px;
        margin-top: 16px;
      }

      .similar-row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
        margin-top: 8px;
      }

      .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 16px;
      }

      .alert {
        display: block;
        margin: 12px 0 0;
        color: var(--pg-danger);
      }

      .wrap {
        overflow-wrap: anywhere;
      }
    `]}_emit(r){this.dispatchEvent(new CustomEvent(r,{bubbles:!0,composed:!0}))}get _failed(){let r=this.view?.state;return r==="failed"||r==="cancelled"||r==="interrupted"}_stateWord(r){switch(this.view?.state){case"failed":return i(r,"cap.live.state.failed");case"cancelled":return i(r,"cap.live.state.cancelled");case"interrupted":return i(r,"cap.live.state.interrupted");default:return null}}_sentence(r,e,t){if(e==="none"){if(t==="no_off_edge")return i(r,"cap.live.failed.no_off_edge");if(t==="no_edge_pair")return i(r,"cap.live.failed.no_edge_pair")}return i(r,`result.verdict_text.${e}`)}_renderTraceBox(r){if(this._failed||this.view?.rise_ms===null||this.view===null)return c;if(this.traceLoading)return o`<div class="trace-box" aria-busy="true">
        <span class="pg-body">${i(r,"common.loading")}</span>
      </div>`;let e=this.trace;if(e===null||!e.ok||e.state!=="ok"||e.trace===null){let u=e!==null&&e.ok&&e.state==="aged"?"traces.aged_tile":e!==null&&e.ok&&e.state==="error"?"chart.error":"chart.empty";return o`<div class="trace-box">
        <span class="pg-body">${i(r,u)}</span>
      </div>`}let t=this.view.rise_ms,n=this.view.fall_ms,s=t!==null?t-Qe*1e3:null,l=n!==null?n+Qe*1e3:e.trace.start_ms+e.trace.step_ms;if(s===null||l===null||l<=s)return o`<div class="trace-box">
        <span class="pg-body">${i(r,"chart.empty")}</span>
      </div>`;let d=this.wide?662:238,p=xe(s,l,this.tz,vt(d,l-s));return o`<pg-trace-chart
      mode="absolute"
      .trace=${e.trace}
      .fromMs=${s}
      .toMs=${l}
      .ticks=${p}
      .riseMs=${t}
      .fallMsAbs=${n}
      .maxW=${Math.max(e.trace.max_w??1,1)}
      .tz=${this.tz}
      .lang=${r}
      .ariaLabel=${i(r,"result.heading_settled")}
    ></pg-trace-chart>`}_renderPreviewTrace(r){let e=this.preview,t=e?.trace??null;if(e===null||t===null||e.rise_ms===null||e.fall_ms===null)return c;let n=e.rise_ms,s=e.fall_ms,l=n-Qe*1e3,d=s+Qe*1e3,p=this.wide?662:238,u=xe(l,d,this.tz,vt(p,d-l));return o`<pg-trace-chart
      mode="absolute"
      .trace=${t}
      .fromMs=${l}
      .toMs=${d}
      .ticks=${u}
      .riseMs=${n}
      .fallMsAbs=${s}
      .windowFromMs=${e.window_start_ms}
      .windowToMs=${e.window_end_ms}
      .maxW=${Math.max(t.max_w??1,1)}
      .tz=${this.tz}
      .lang=${r}
      .height=${this.wide?160:144}
      .ariaLabel=${i(r,"result.heading_preview")}
    ></pg-trace-chart>`}_renderValues(r,e){let t=i(r,"common.na"),n=M(e.rise_ms,this.tz)??t,s=M(e.fall_ms,this.tz)??t,l=N(e.step_w)??t,d=z(e.dur_s)??t,p=H(r,e.energy_wh)??t;return o`<dl class="values pg-body">
      <dt class="pg-term">${i(r,"result.on")}</dt>
      <dd>${n}</dd>
      <dt class="pg-term">${i(r,"result.off")}</dt>
      <dd>${s}</dd>
      <dt class="pg-term">${i(r,"runs.col.step")}</dt>
      <dd>${l}</dd>
      <dt class="pg-term">${i(r,"runs.col.duration")}</dt>
      <dd>${d}</dd>
      <dt class="pg-term">${i(r,"runs.col.energy")}</dt>
      <dd>${p}</dd>
    </dl>`}_renderSimilar(r,e){return o`<h4 class="pg-heading">${i(r,"result.similar_heading")}</h4>
      ${e.length===0?o`<p class="body pg-body">${i(r,"result.similar_none")}</p>`:e.map(t=>o`<div class="similar-row">
              <span class="pg-body wrap">${t.name??i(r,"candidate.unnamed")}</span>
              <pg-chip
                .label=${t.kind==="device"?i(r,"compare.kind_device"):i(r,"compare.kind_candidate")}
              ></pg-chip>
              <span class="pg-label"
                >${N(t.step_w)??i(r,"common.na")} ·
                ${z(t.dur_s)??i(r,"common.na")}</span
              >
            </div>`)}`}_renderTwin(r,e,t){if(!e||t===null||t===void 0)return c;let n=t.name??i(r,"candidate.unnamed");return o`<div class="body">
      <pg-chip .label=${i(r,"result.twin")}></pg-chip>
      <pg-notice .label=${i(r,"result.twin_text",{name:n})}></pg-notice>
    </div>`}_renderEarlier(r){let e=this.view?.earlier;if(e==null||e.n===null)return o`<p class="body pg-label">${i(r,"result.earlier_unavailable")}</p>`;let t=e.days??0,n=e.n===1?"result.earlier.one":"result.earlier.other";return o`<p class="body pg-label">
      ${i(r,n,{n:e.n,days:t})}
    </p>`}_renderTeaching(r){let e=this.view?.attached_as;return e==="target_gone"?o`<p class="body pg-label">${i(r,"result.target_gone")}</p>`:o`<p class="body pg-label">${i(r,e==="not_teaching"?"result.teaching_no":"result.teaching_yes")}</p>`}_renderActions(r){return o`<div class="actions">
      ${this._failed?c:o`<pg-button
            variant="outlined"
            .label=${i(r,"result.reassign")}
            .disabled=${this.disabled}
            @click=${()=>this._emit("pg-reassign")}
          ></pg-button>`}
      <pg-button
        variant="outlined"
        .label=${i(r,"result.delete")}
        .disabled=${this.disabled}
        @click=${()=>this._emit("pg-delete")}
      ></pg-button>
    </div>`}_renderLive(r){let e=this.view;if(e===null)return o`<section class="card">
        <h3 class="pg-heading">${i(r,"result.heading_settled")}</h3>
        <p class="body pg-body">${i(r,"cap.live.none")}</p>
      </section>`;let n=this._stateWord(r)??i(r,`result.verdict.${e.verdict??"none"}`),s=e.flags;return o`<section class="card">
      <h3 class="pg-heading">${i(r,"result.heading_settled")}</h3>
      <div class="row"><pg-chip .label=${n}></pg-chip></div>
      <p class="body pg-body">${this._sentence(r,e.verdict??"none",e.reason_code)}</p>
      ${!this._failed&&s.length>0?o`<ul class="flags pg-label">
            ${s.map(l=>o`<li>${i(r,`result.flag.${l}`)}</li>`)}
          </ul>`:c}
      ${this._failed?c:o`
            ${this._renderValues(r,e)} ${this._renderTraceBox(r)}
            ${this._renderSimilar(r,e.similar)} ${this._renderTwin(r,e.near_twin,e.twin)}
            ${this._renderEarlier(r)} ${this._renderTeaching(r)}
          `}
      ${this._renderActions(r)}
    </section>`}_renderPreviewLoading(r){return o`<section class="card" aria-busy="true">
      <h3 class="pg-heading" id="pg-preview-heading" tabindex="-1">
        ${i(r,"result.heading_preview")}
      </h3>
      <div class="ph verdict"></div>
      <div class="ph dl"></div>
      <div class="ph chart"></div>
    </section>`}_renderSaved(r){let e=this.saved?.name??i(r,"candidate.unnamed");return o`<section class="card" id="pg-saved" tabindex="-1">
      <h3 class="pg-heading">${i(r,"result.heading_preview")}</h3>
      <p class="body pg-body" role="status" id="pg-saved-msg">
        ${i(r,"result.created",{name:e})}
      </p>
      <div class="actions">
        <pg-button
          variant="text"
          .label=${i(r,"result.open_review")}
          @click=${()=>this._emit("pg-open-review")}
        ></pg-button>
      </div>
    </section>`}_renderPreview(r){if(this.saved!==null)return this._renderSaved(r);let e=this.preview;if(e===null)return this.previewLoading?this._renderPreviewLoading(r):c;let t=e.verdict??"none",n=this.previewLoading||this.creating,s=e.window_start_ms!==null&&e.window_end_ms!==null;return o`<section class="card" aria-busy=${n?"true":c}>
      <h3 class="pg-heading" id="pg-preview-heading" tabindex="-1">
        ${i(r,"result.heading_preview")}
      </h3>
      <div class="row">
        <pg-chip .label=${i(r,`result.verdict.${t}`)}></pg-chip>
        <span class="pg-label">${i(r,"result.nothing_saved")}</span>
        ${this.stale?o`<pg-chip .label=${i(r,"result.stale_chip")}></pg-chip>`:c}
        ${this.resnap?o`<pg-chip .label=${i(r,"result.resnap_chip")}></pg-chip>`:c}
      </div>
      ${this.resnap?o`<p class="body pg-body status" role="status" id="pg-resnap" tabindex="-1">
            ${i(r,"result.resnap")}
          </p>`:c}
      <p class="body pg-body">${this._sentence(r,t,e.reason_code)}</p>
      ${e.flags.length>0?o`<ul class="flags pg-label">
            ${e.flags.map(l=>o`<li>${i(r,`result.flag.${l}`)}</li>`)}
          </ul>`:c}
      ${this._renderValues(r,e)}
      ${s?o`<p class="body pg-label">
            ${i(r,"result.window_echo",{from:M(e.window_start_ms,this.tz)??"",to:M(e.window_end_ms,this.tz)??""})}
          </p>`:c}
      ${this._renderPreviewTrace(r)}
      ${this._renderSimilar(r,e.similar)}
      ${this._renderTwin(r,e.near_twin,e.twin)}
      ${this.createError!==null?o`<p class="alert pg-body" role="alert">${this.createError}</p>`:c}
      ${t==="none"?o`<p class="body pg-label">${i(r,"result.create_none_hint")}</p>`:o`<div class="actions">
            <pg-button
              variant="filled"
              .label=${i(r,this.creating?"result.create_pending":"result.create")}
              .disabled=${!this.createReady}
              @click=${()=>this._emit("pg-create")}
            ></pg-button>
          </div>`}
    </section>`}render(){let r=this.lang??"en";return this.mode==="preview"?this._renderPreview(r):this._renderLive(r)}};customElements.get("pg-capture-result")||customElements.define("pg-capture-result",ur);var hr=class extends f{constructor(){super(...arguments);this._plotW=1;this._plotH=1;this._ro=null;this._downX=0;this._downY=0;this._dragging=!1;this._dragToX=0;this._raf=null;this._dragStartX=0;this._handleWhich=null;this._handleGrabDx=0;this._handleStartDraft=null;this._onToggleArm=()=>{this._armed=!this._armed,this._emit("pg-arm",this._armed)};this._onDrawPointerDown=e=>{if(this.disabled||e.pointerType==="touch"&&!this._armed)return;let t=e.currentTarget;t.setPointerCapture(e.pointerId);let n=t.getBoundingClientRect();this._dragging=!0,this._downX=e.clientX-n.left,this._downY=e.clientY-n.top,this._dragStartX=this._downX,this._dragToX=this._downX};this._onDrawPointerMove=e=>{if(!this._dragging)return;let n=e.currentTarget.getBoundingClientRect();this._dragToX=e.clientX-n.left,this._raf===null&&(this._raf=requestAnimationFrame(()=>{this._raf=null,this._paintDrag(this._dragStartX,this._dragToX)}))};this._finishDrag=(e,t)=>{if(!this._dragging)return;this._dragging=!1;let n=e.currentTarget;try{n.releasePointerCapture(e.pointerId)}catch{}if(this._raf!==null&&(cancelAnimationFrame(this._raf),this._raf=null),t){this.requestUpdate();return}e.pointerType;let s=Qr(this._dragStartX,this._dragToX,this._plotW,this._view);if(s===null){this.draft===null&&(this._tooShort=!0),this.requestUpdate();return}this._tooShort=!1,this._armed=!1,this._emit("pg-draft",s)};this._tooShort=!1;this._onDrawPointerUp=e=>{this._finishDrag(e,!1)};this._onDrawPointerCancel=e=>{this._finishDrag(e,!0)};this._onHandleKey=(e,t)=>{if(this.draft===null)return;let n=rn(t.key,t.shiftKey,e,this.draft,this._view);n!==this.draft&&(t.preventDefault(),this._emit("pg-draft",n))};this._onHandlePointerDown=(e,t)=>{if(this.disabled||this.draft===null)return;let n=e==="start"?this.draft.start.ms:this.draft.end.ms;if(n===null)return;let s=this.renderRoot.querySelector(".overlay");if(s===null)return;let l=s.getBoundingClientRect();this._handleGrabDx=t.clientX-l.left-de(n,this._plotW,this._view),t.currentTarget.setPointerCapture(t.pointerId),this._handleWhich=e,this._handleStartDraft=this.draft};this._onHandlePointerMove=e=>{if(this._handleWhich===null||this.draft===null)return;let t=this.renderRoot.querySelector(".overlay");if(t===null)return;let n=t.getBoundingClientRect(),s=e.clientX-n.left,l=en(this.draft,this._handleWhich,s-this._handleGrabDx,this._plotW,this._view);(l.start.ms!==this.draft.start.ms||l.end.ms!==this.draft.end.ms)&&this._emit("pg-draft",l)};this._onHandlePointerUp=e=>{if(this._handleWhich!==null){try{e.currentTarget.releasePointerCapture(e.pointerId)}catch{}this._handleWhich=null,this._handleStartDraft=null}};this._onHandlePointerCancel=e=>{if(this._handleWhich===null)return;try{e.currentTarget.releasePointerCapture(e.pointerId)}catch{}let t=this._handleStartDraft;this._handleWhich=null,this._handleStartDraft=null,t!==null&&this._emit("pg-draft",t)};this._onInputChange=(e,t)=>{let n=this.draft??{start:{ms:null,typed:null},end:{ms:null,typed:null}},s=t.target.value,l=nn(s,this.tz),d=e==="start"?{start:l,end:n.end}:{start:n.start,end:l},p=sn(d,this._view);p!==null&&this._emit("pg-pan",p),this._emit("pg-draft",d)};this._onClear=()=>{this._tooShort=!1,this._emit("pg-draft",null)};this._onPreview=()=>{this.previewReason!==null||this.previewPending||this.disabled||this._emit("pg-preview",void 0)};this._onKeyDown=e=>{e.key==="Escape"&&this._armed&&(this._armed=!1,e.stopPropagation())}}static{this.properties={lang:{type:String},tz:{type:String},rangeS:{type:Number},wide:{type:Boolean},viewFrom:{type:Number},viewTo:{type:Number},bufferStartMs:{type:Number},draft:{attribute:!1},swapping:{type:Boolean},disabled:{type:Boolean},previewReason:{type:String},previewPending:{type:Boolean},previewError:{type:String},previewErrorCode:{type:String},_armed:{state:!0}}}static{this.styles=[_,ue,g`
      :host {
        display: block;
      }

      .overlay {
        position: absolute;
        left: 44px;
        right: 12px;
        top: 12px;
        user-select: none;
      }

      .overlay.wide {
        height: 188px;
      }

      .overlay.short {
        height: 148px;
      }

      .overlay[hidden] {
        display: none;
      }

      .band-svg,
      .draw-layer {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
      }

      .draw-layer {
        touch-action: pan-y pinch-zoom;
        cursor: crosshair;
      }

      .draw-layer[data-armed="true"] {
        touch-action: none;
      }

      .band-fill {
        fill: var(--pg-accent);
        fill-opacity: var(--pg-chart-band-opacity);
      }

      .band-edge {
        stroke: var(--pg-accent);
        stroke-width: 2;
        stroke-dasharray: 4 4;
      }

      .armed-outline {
        fill: none;
        stroke: var(--pg-accent);
        stroke-width: 2;
        stroke-dasharray: 8 4;
      }

      .handle {
        position: absolute;
        top: 0;
        height: 100%;
        width: 44px;
        padding: 0;
        border: 0;
        background: transparent;
        cursor: ew-resize;
        touch-action: none;
      }

      .handle.start {
        left: calc(var(--pg-hs-x, 0px) - 44px);
      }

      .handle.end {
        left: var(--pg-he-x, 0px);
      }

      .handle .grip {
        position: absolute;
        top: 50%;
        transform: translateY(-50%);
        width: 16px;
        height: 32px;
        border: 2px solid var(--pg-accent);
        border-radius: 8px;
        background: var(--pg-surface);
      }

      .handle.start .grip {
        right: 0;
      }

      .handle.end .grip {
        left: 0;
      }

      .handle .grip::before,
      .handle .grip::after {
        content: "";
        position: absolute;
        top: 8px;
        bottom: 8px;
        width: 1px;
        background: var(--pg-accent);
      }

      .handle .grip::before {
        left: 4px;
      }

      .handle .grip::after {
        right: 4px;
      }

      .controls {
        display: flex;
        flex-direction: column;
        gap: 8px;
        margin-top: 8px;
      }

      .row {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 12px;
      }

      .arm {
        box-sizing: border-box;
        min-height: 44px;
        padding-inline: 16px;
        border: 1px solid var(--pg-control-border);
        border-radius: 8px;
        background: transparent;
        color: var(--pg-text);
        font: inherit;
        cursor: pointer;
      }

      .arm[aria-pressed="true"] {
        background: var(--pg-selected);
        border: 1px solid var(--pg-accent);
        box-shadow: inset 0 0 0 1px var(--pg-accent);
      }

      .preview {
        box-sizing: border-box;
        min-height: 44px;
        padding-inline: 16px;
        border: 1px solid var(--pg-control-border);
        border-radius: 8px;
        background: transparent;
        color: var(--pg-text);
        font: inherit;
        font-weight: 500;
        cursor: pointer;
      }

      .preview:hover:not([aria-disabled="true"]) {
        background: var(--pg-hover);
      }

      .preview[aria-disabled="true"] {
        color: var(--pg-text-2);
        cursor: default;
      }

      .alert {
        margin: 0;
        color: var(--pg-danger);
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        overflow: hidden;
        clip: rect(0 0 0 0);
        white-space: nowrap;
      }

      .inputs {
        display: grid;
        grid-template-columns: 1fr;
        gap: 12px;
      }

      @container (min-width: 540px) {
        .inputs {
          grid-template-columns: 1fr 1fr;
        }
      }

      .status {
        margin: 0;
        color: var(--pg-text-2);
      }

      .wrap {
        overflow-wrap: anywhere;
      }
    `]}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure())),this.addEventListener("keydown",this._onKeyDown)}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null,this.removeEventListener("keydown",this._onKeyDown),this._raf!==null&&(cancelAnimationFrame(this._raf),this._raf=null)}updated(){let e=this.renderRoot.querySelector(".overlay");e&&this._ro&&this._ro.observe(e),this._measure(),this._paintBand()}_measure(){let e=this.renderRoot.querySelector(".overlay");if(e){let t=e.getBoundingClientRect();t.width>0&&t.height>0&&(this._plotW=t.width,this._plotH=t.height)}}willUpdate(e){e.has("rangeS")&&!this._drawEnabled&&(this._armed=!1)}get _drawEnabled(){return Pe(this.rangeS)}get _view(){return{from:this.viewFrom,to:this.viewTo}}_emit(e,t){this.dispatchEvent(new CustomEvent(e,{detail:t,bubbles:!0,composed:!0}))}_paintBand(){let e=this.renderRoot.querySelector(".overlay");if(e===null||!this._drawEnabled||this._dragging)return;let t=e.querySelector(".band-fill"),n=e.querySelector(".band-edge.start"),s=e.querySelector(".band-edge.end");if(t===null||n===null||s===null)return;let l=tn(this.draft,this._plotW,this._view),d=l?l.startX:0,p=l?l.endX:0;t.setAttribute("x",String(l?l.x:0)),t.setAttribute("width",String(l?l.w:0)),n.setAttribute("x1",String(d)),n.setAttribute("x2",String(d)),s.setAttribute("x1",String(p)),s.setAttribute("x2",String(p)),e.style.setProperty("--pg-hs-x",`${d}px`),e.style.setProperty("--pg-he-x",`${p}px`)}_paintDrag(e,t){let n=this.renderRoot.querySelector(".overlay");if(n===null)return;let s=Math.max(0,Math.min(this._plotW,e)),l=Math.max(0,Math.min(this._plotW,t)),d=Math.min(s,l),p=Math.abs(l-s),u=n.querySelector(".band-fill"),m=n.querySelector(".band-edge.start"),v=n.querySelector(".band-edge.end");u?.setAttribute("x",String(d)),u?.setAttribute("width",String(p)),m?.setAttribute("x1",String(s)),m?.setAttribute("x2",String(s)),v?.setAttribute("x1",String(l)),v?.setAttribute("x2",String(l))}get _invalidEdges(){let e=this.previewErrorCode;if(e===null)return{start:!1,end:!1};if(e==="ambiguous_local_time"||e==="nonexistent_local_time"){let t=(this.draft?.start.typed??null)!==null,n=(this.draft?.end.typed??null)!==null;if(t!==n)return{start:t,end:n}}return{start:!0,end:!0}}_overlay(){let e=this.draft,t=e?.start.ms??null,n=e?.end.ms??null,s=t===null?null:de(t,this._plotW,this._view),l=n===null?null:de(n,this._plotW,this._view),d=this.swapping;return o`<div
      class="overlay ${this.wide?"wide":"short"}"
      ?hidden=${d}
      aria-hidden=${d?"true":c}
    >
      <svg class="band-svg" preserveAspectRatio="none" aria-hidden="true">
        <rect class="band-fill" x="0" y="0" width="0" height="100%"></rect>
        <line class="band-edge start" x1="0" y1="0" x2="0" y2="100%"></line>
        <line class="band-edge end" x1="0" y1="0" x2="0" y2="100%"></line>
        ${this._armed?y`<rect class="armed-outline" x="0" y="0" width="100%" height="100%"></rect>`:c}
      </svg>
      <div
        class="draw-layer"
        data-armed=${this._armed?"true":"false"}
        aria-hidden=${s===null&&l===null?"true":c}
        @pointerdown=${this._onDrawPointerDown}
        @pointermove=${this._onDrawPointerMove}
        @pointerup=${this._onDrawPointerUp}
        @pointercancel=${this._onDrawPointerCancel}
      ></div>
      ${s!==null?o`<button
            class="handle start"
            type="button"
            role="slider"
            tabindex="0"
            aria-label=${i(this.lang??"en","win.handle_start")}
            aria-valuemin=${this.viewFrom}
            aria-valuemax=${this.viewTo}
            aria-valuenow=${t??this.viewFrom}
            aria-valuetext=${M(t,this.tz)??""}
            @keydown=${p=>this._onHandleKey("start",p)}
            @pointerdown=${p=>this._onHandlePointerDown("start",p)}
            @pointermove=${this._onHandlePointerMove}
            @pointerup=${this._onHandlePointerUp}
            @pointercancel=${this._onHandlePointerCancel}
          >
            <span class="grip"></span>
          </button>`:c}
      ${l!==null?o`<button
            class="handle end"
            type="button"
            role="slider"
            tabindex="0"
            aria-label=${i(this.lang??"en","win.handle_end")}
            aria-valuemin=${this.viewFrom}
            aria-valuemax=${this.viewTo}
            aria-valuenow=${n??this.viewTo}
            aria-valuetext=${M(n,this.tz)??""}
            @keydown=${p=>this._onHandleKey("end",p)}
            @pointerdown=${p=>this._onHandlePointerDown("end",p)}
            @pointermove=${this._onHandlePointerMove}
            @pointerup=${this._onHandlePointerUp}
            @pointercancel=${this._onHandlePointerCancel}
          >
            <span class="grip"></span>
          </button>`:c}
    </div>`}_status(e){let t=this.draft,n=t===null?null:an(t);if(t===null||n===null)return this._tooShort?o`<p class="status pg-label" role="status">
          ${i(e,"win.too_short_drag")}
        </p>`:o`<p class="status pg-label" role="status">
        ${i(e,"win.status_none")}
      </p>`;let s=M(t.start.ms,this.tz)??"",l=M(t.end.ms,this.tz)??"",d=z(n===null?null:n/1e3)??"";return o`<p class="status pg-label wrap" role="status">
        ${i(e,"win.status_set",{from:s,to:l,duration:d})}
      </p>
      <p class="pg-label">${i(e,"win.span",{duration:d})}</p>`}_inputs(e){let t=this.draft,n=t===null?"":t.start.typed??ye(t.start.ms,this.tz)??"",s=t===null?"":t.end.typed??ye(t.end.ms,this.tz)??"",l=this._invalidEdges;return o`<div class="inputs">
      <label class="field-row">
        <span class="pg-label">${i(e,"win.start")}</span>
        <input
          type="datetime-local"
          step="30"
          .value=${n}
          ?disabled=${this.disabled}
          aria-invalid=${l.start?"true":c}
          @change=${d=>this._onInputChange("start",d)}
        />
      </label>
      <label class="field-row">
        <span class="pg-label">${i(e,"win.end")}</span>
        <input
          type="datetime-local"
          step="30"
          .value=${s}
          ?disabled=${this.disabled}
          aria-invalid=${l.end?"true":c}
          @change=${d=>this._onInputChange("end",d)}
        />
      </label>
    </div>
    <p class="field-hint pg-label">${i(e,"win.tz",{tz:this.tz})}</p>`}_actions(e){let t=this.previewReason;return o`${this.previewError!==null?o`<p class="alert pg-body" role="alert">${this.previewError}</p>`:c}
      <div class="row">
        <button
          class="preview"
          type="button"
          aria-disabled=${t!==null?"true":"false"}
          aria-describedby=${t!==null?"pg-preview-reason":c}
          @click=${this._onPreview}
        >
          ${this.previewPending?i(e,"win.preview_pending"):i(e,"win.preview")}
        </button>
        ${t!==null?o`<span class="visually-hidden" id="pg-preview-reason">${t}</span>`:c}
      </div>`}render(){let e=this.lang??"en";return this._drawEnabled?o`${this._overlay()}
      <div class="controls">
      <div class="row">
        <button
          class="arm"
          type="button"
          aria-pressed=${this._armed?"true":"false"}
          @click=${this._onToggleArm}
        >
          ${this._armed?i(e,"win.disarm"):i(e,"win.arm")}
        </button>
        <pg-button
          variant="text"
          .label=${i(e,"win.clear")}
          .disabled=${this.disabled||this.draft===null}
          @click=${this._onClear}
        ></pg-button>
      </div>
      ${this._armed?o`<p class="pg-label">${i(e,"win.armed_hint")}</p>`:c}
      ${this._status(e)} ${this._inputs(e)} ${this._actions(e)}
    </div>`:o`<div class="controls">
        <p class="pg-body">${i(e,"win.zoom_hint")}</p>
      </div>`}};customElements.get("pg-window-select")||customElements.define("pg-window-select",hr);var Bi=[{value:"3600",label:"1 h"},{value:"21600",label:"6 h"},{value:"86400",label:"24 h"},{value:"604800",label:"7 d"}],Ta=10*6e4,Pa=0,gr=class extends f{constructor(){super(...arguments);this._w=0;this._ro=null;this._uid=`pg-resi-gap-${Pa+=1}`;this._onSegment=e=>{let t=Number(e.detail);Number.isFinite(t)&&t!==this.rangeS&&this._emit("pg-range",t)};this._onEarlier=()=>{let e=this.answer;e!==null&&this._emit("pg-page",e.start_ms)};this._onLater=()=>{let e=this.answer;e!==null&&this._emit("pg-page",e.end_ms+this.rangeS*1e3)};this._onRetry=()=>{this._emit("pg-residual-retry",null)};this._onPlotPointerUp=e=>{if(Pe(this.rangeS))return;let t=this.answer;if(t===null)return;let n=e.clientX-this._downX,s=e.clientY-this._downY;if(!mi(n,s))return;let l=Pt(this._w),d=e.currentTarget.getBoundingClientRect(),p=e.clientX-d.left-O.left,u=l.w>0?Math.min(1,Math.max(0,p/l.w)):0,m=t.start_ms+u*(t.end_ms-t.start_ms),v=fi(m,t.buffer_start_ms,Math.max(t.end_ms,Date.now()));this._emit("pg-zoom",v)};this._downX=0;this._downY=0;this._onPlotPointerDown=e=>{this._downX=e.clientX,this._downY=e.clientY}}static{this.properties={lang:{type:String},tz:{type:String},rangeS:{type:Number},answer:{attribute:!1},loading:{type:Boolean},error:{type:String},draft:{attribute:!1},snapped:{attribute:!1},previewReason:{type:String},previewPending:{type:Boolean},previewError:{type:String},previewErrorCode:{type:String}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      .card {
        box-sizing: border-box;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        padding: 16px;
      }

      h3 {
        margin: 0 0 8px;
      }

      .intro {
        margin: 0 0 16px;
        color: var(--pg-text-2);
      }

      .controls {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 12px;
        margin-bottom: 12px;
      }

      .pager {
        display: inline-flex;
        align-items: center;
        gap: 8px;
      }

      .page-button {
        box-sizing: border-box;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 44px;
        height: 44px;
        border: 1px solid var(--pg-control-border);
        border-radius: 8px;
        background: transparent;
        color: var(--pg-text);
        cursor: pointer;
      }

      .page-button[aria-disabled="true"] {
        color: var(--pg-text-2);
        cursor: not-allowed;
      }

      .readout {
        min-width: 8ch;
        text-align: center;
        color: var(--pg-text);
      }

      figure {
        margin: 0;
        display: block;
        position: relative;
      }

      figure svg {
        display: block;
        width: 100%;
        /* The y unit sits 4 px above the plot top, slightly above the viewBox. */
        overflow: visible;
      }

      .plot.zoom {
        cursor: zoom-in;
      }

      .gridline {
        stroke: var(--pg-chart-grid);
        stroke-width: 1;
      }

      .axis {
        stroke: var(--pg-chart-axis);
        stroke-width: 1;
      }

      .series {
        fill: none;
        stroke: var(--pg-chart-b);
        stroke-width: 1.5;
        stroke-linejoin: round;
        stroke-linecap: butt;
      }

      .snapped {
        stroke: var(--pg-text);
        stroke-width: 2;
      }

      text {
        fill: var(--pg-chart-label);
        font-size: 12px;
        font-weight: 400;
      }

      .chart-box {
        box-sizing: border-box;
        display: flex;
        align-items: center;
        justify-content: center;
        border-radius: 8px;
        background: var(--pg-chip);
        color: var(--pg-text-2);
      }

      .chart-box.tall {
        height: 240px;
      }

      .chart-box.short {
        height: 200px;
      }

      .legend {
        display: flex;
        flex-wrap: wrap;
        gap: 16px;
        margin: 8px 0 0;
        color: var(--pg-chart-label);
      }

      .legend .item {
        display: inline-flex;
        align-items: center;
        gap: 8px;
      }

      .legend .line-sample,
      .legend .draft-sample {
        display: block;
        flex: 0 0 auto;
        width: 24px;
        height: 8px;
      }

      .legend .gap-sample {
        width: 16px;
        height: 16px;
        box-sizing: border-box;
        border: 1px solid var(--pg-chart-axis);
        background-image: radial-gradient(var(--pg-chart-hatch) 1px, transparent 1px);
        background-size: 4px 4px;
      }

      .footer {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .retry {
        margin-top: 8px;
      }

      .wrap {
        overflow-wrap: anywhere;
      }
    `]}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure()))}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null}firstUpdated(){this._observe(),this._measure()}updated(){this._observe(),this._measure()}_observe(){this._ro&&this._ro.observe(this)}_measure(){let e=Math.round(this.getBoundingClientRect().width);e!==this._w&&(this._w=e,this.requestUpdate())}get _narrow(){return this._w>0&&this._w<540}_emit(e,t){this.dispatchEvent(new CustomEvent(e,{detail:t,bubbles:!0,composed:!0}))}get _hasData(){let e=this.answer?.trace;return e==null?!1:e.w.some(t=>t!==null)}_yOfFactory(e,t,n){let s=O.top;return l=>s+n-(l-e)/(t-e)*n}_chart(){let e=this.lang??"en",t=this.tz??"UTC",n=this.answer;if(n===null)return c;let s=n.trace;if(s===null)return c;let l=Math.max(1,this._w),d=Pt(l),p=l>=540?240:200,u=O.left,m=O.top,v=n.start_ms,w=n.end_ms,x=Math.max(1,w-v),C=li(s.min_w??0,s.max_w??1),A=l>=540?4:3,K=R=>u+Ye(R,v,w,d.w),D=this._yOfFactory(C.lo,C.hi,d.h),b=Xe(s),B=b.map(R=>R.w===null?null:{x:K(R.t),y:D(R.w)}),G=ae(B),L=b.map(R=>({t:R.t-v,w:R.w})),se=je(L,x,d.w),T=ie(C.hi,A,C.lo),X=_i(w,this.rangeS,d.w,t),Me=bi(X,t,x,d.w),Rr=this.rangeS===604800,Vi=!Pe(this.rangeS);return o`
      <figure>
        <svg
          width=${l}
          height=${p}
          viewBox="0 0 ${l} ${p}"
          role="img"
          aria-label=${this._ariaLabel(e)}
          class=${Vi?"plot zoom":"plot"}
          @pointerdown=${this._onPlotPointerDown}
          @pointerup=${this._onPlotPointerUp}
        >
          <defs>
            <pattern id=${this._uid} width="4" height="4" patternUnits="userSpaceOnUse">
              <circle cx="1" cy="1" r="0.5" fill="var(--pg-chart-hatch)"></circle>
            </pattern>
          </defs>
          ${T.map(R=>y`<line
              class="gridline"
              x1=${u}
              y1=${D(R)}
              x2=${u+d.w}
              y2=${D(R)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${se.map(R=>y`<rect
              x=${u+R.x}
              y=${m}
              width=${R.w}
              height=${d.h}
              fill=${`url(#${this._uid})`}
            ></rect>`)}
          ${G?y`<path class="series" d=${G} vector-effect="non-scaling-stroke"></path>`:c}
          ${this._snappedLines(v,w,K,m,d.h)}
          ${y`<line class="axis" x1=${u} y1=${D(0)} x2=${u+d.w} y2=${D(0)} vector-effect="non-scaling-stroke"></line>`}
          ${y`<line class="axis" x1=${u} y1=${m} x2=${u} y2=${m+d.h} vector-effect="non-scaling-stroke"></line>`}
          ${y`<text x=${u-8} y=${m-6} text-anchor="end">${i(e,"chart.unit")}</text>`}
          ${T.map(R=>y`<text x=${u-8} y=${D(R)+4} text-anchor="end"
              >${Math.round(R)}</text
            >`)}
          ${X.map((R,Oi)=>{let Ae=K(R),et=Me[Oi]?Ve(R,t,e):null,Ii=Rr?et??"":M(R,t)?.slice(0,5)??"";return y`<g>
              <line
                class="tick"
                x1=${Ae}
                y1=${D(0)}
                x2=${Ae}
                y2=${D(0)+4}
                stroke="var(--pg-chart-axis)"
                stroke-width="1"
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${Ae} y=${m+d.h+16} text-anchor="middle">${Ii}</text>
              ${!Rr&&et?y`<text x=${Ae} y=${m+d.h+28} text-anchor="middle">${et}</text>`:c}
            </g>`})}
        </svg>
        <pg-window-select
          .lang=${e}
          .tz=${t}
          .rangeS=${this.rangeS}
          .wide=${l>=540}
          .viewFrom=${v}
          .viewTo=${w}
          .bufferStartMs=${n.buffer_start_ms}
          .draft=${this.draft}
          .swapping=${this.loading}
          .previewReason=${this.previewReason}
          .previewPending=${this.previewPending}
          .previewError=${this.previewError}
          .previewErrorCode=${this.previewErrorCode}
        ></pg-window-select>
      </figure>
    `}_ariaLabel(e){let t=this.answer;if(t===null)return"";let n=M(t.start_ms,this.tz)??"",s=M(t.end_ms,this.tz)??"",l=t.trace?.min_w??0,d=t.trace?.max_w??0,p=i(e,"chart.residual_summary",{from:n,to:s,min:Math.round(l),max:Math.round(d)}),u=t.trace?.gaps??0;return u===1?p+=" "+i(e,"chart.residual_gaps.one"):u>1&&(p+=" "+i(e,"chart.residual_gaps.other",{n:u})),p}_legend(e){let t=this.answer?.trace?.gaps??0;return o`<div class="legend pg-label">
      <span class="item"
        ><svg
          class="line-sample"
          width="24"
          height="8"
          viewBox="0 0 24 8"
          aria-hidden="true"
          focusable="false"
        >
          <line
            x1="0"
            y1="4"
            x2="24"
            y2="4"
            stroke="var(--pg-chart-b)"
            stroke-width="2"
            vector-effect="non-scaling-stroke"
          ></line>
        </svg>${i(e,"chart.residual_name")}</span
      >
      ${t>0?o`<span class="item"
            ><span class="gap-sample"></span>${i(e,"chart.gap_legend")}</span
          >`:c}
      ${this.draft!==null?o`<span class="item"
            ><svg
              class="draft-sample"
              width="24"
              height="8"
              viewBox="0 0 24 8"
              aria-hidden="true"
              focusable="false"
            >
              <rect
                x="1"
                y="1"
                width="22"
                height="6"
                fill="var(--pg-accent)"
                fill-opacity="var(--pg-chart-band-opacity)"
                stroke="var(--pg-accent)"
                stroke-width="2"
                stroke-dasharray="4 4"
              ></rect>
            </svg>${i(e,"win.legend_draft")}</span
          >`:c}
    </div>`}_footer(e){let t=this.answer;if(t===null)return c;let n=M(t.loaded_at_ms,this.tz);return o`<p class="footer pg-label">
      ${i(e,"chart.loaded_at",{time:n??""})} ·
      ${i(e,"win.tz",{tz:this.tz})}
    </p>`}_controls(e){let t=this.answer,n=Date.now(),s=t!==null&&Mt(t.start_ms,t.buffer_start_ms),l=t!==null&&vi(t.end_ms,n),d=t!==null?F(t.start_ms,t.end_ms,this.tz,e)??"":"",p=t!==null&&t.buffer_start_ms!==null&&!Mt(t.start_ms,t.buffer_start_ms);return o`
      <div class="controls">
        <pg-segmented
          .options=${Bi}
          .value=${String(this.rangeS)}
          .ariaLabel=${i(e,"win.range_label")}
          ?full=${this._narrow}
          @pg-change=${this._onSegment}
        ></pg-segmented>
        <div class="pager">
          <button
            class="page-button"
            type="button"
            aria-label=${i(e,"win.earlier")}
            aria-disabled=${s?c:"true"}
            ?disabled=${!s}
            @click=${this._onEarlier}
          >
            <pg-icon icon="chevron-left"></pg-icon>
          </button>
          <span class="readout pg-label wrap">${d}</span>
          <button
            class="page-button"
            type="button"
            aria-label=${i(e,"win.later")}
            aria-disabled=${l?c:"true"}
            ?disabled=${!l}
            @click=${this._onLater}
          >
            <pg-icon icon="chevron-right"></pg-icon>
          </button>
        </div>
      </div>
      ${p?o`<p class="pg-label" role="status">
            ${i(e,"win.buffer_start",{when:S(t.buffer_start_ms,this.tz,e)??""})}
          </p>`:c}
    `}_staleNotice(e){let t=this.answer;return t===null||t.newest_ms===null||t.loaded_at_ms-t.newest_ms<=Ta?c:o`<pg-notice
      .label=${i(e,"chart.stale_buffer",{when:S(t.newest_ms,this.tz,e)??""})}
    ></pg-notice>`}_snappedLines(e,t,n,s,l){let d=this.snapped;if(d===null)return c;let p=[];for(let u of[d.rise_ms,d.fall_ms])u!==null&&u>=e&&u<=t&&p.push(n(u));return p.length===0?c:p.map(u=>y`<line
          class="snapped"
          x1=${u}
          y1=${s}
          x2=${u}
          y2=${s+l}
          vector-effect="non-scaling-stroke"
        ></line>`)}render(){let e=this.lang??"en",t=this.answer===null&&this.loading,n=`chart-box ${this._w>=540?"tall":"short"}`;return o`<section class="card">
      <h3 class="pg-heading">${i(e,"win.heading")}</h3>
      <p class="intro pg-body">${i(e,"win.intro")}</p>
      ${this._controls(e)} ${this._staleNotice(e)}
      <div aria-busy=${this.loading?"true":c}>
        ${t?o`<div class=${n}>
              <span class="pg-label">${i(e,"common.loading")}</span>
            </div>`:this.error!==null?o`<div class=${n}>
                <span class="pg-body">${i(e,"chart.error")}</span>
              </div>
              <pg-button
                class="retry"
                variant="outlined"
                .label=${i(e,"error.retry")}
                @click=${this._onRetry}
              ></pg-button>`:this._hasData?o`${this._chart()} ${this._legend(e)}`:o`<div class=${n}>
                  <span class="pg-body">${i(e,"chart.empty")}</span>
                </div>`}
      </div>
      ${this.loading&&this.answer!==null?o`<p class="pg-label" role="status">
            ${i(e,"win.loading_range",{range:Bi.find(s=>Number(s.value)===this.rangeS)?.label??""})}
          </p>`:c}
      ${this._footer(e)}
    </section>`}};customElements.get("pg-residual-chart")||customElements.define("pg-residual-chart",gr);var mr=class extends f{static{this.properties={lang:{type:String},tz:{type:String},wide:{type:Boolean},targets:{attribute:!1},targetsLoading:{type:Boolean},targetsError:{type:String},open:{attribute:!1},latest:{attribute:!1},trace:{attribute:!1},traceLoading:{type:Boolean},state:{type:String},reasonCode:{type:String},maxOpenMin:{type:Number},target:{attribute:!1},name:{type:String},targetGone:{type:Boolean},pending:{type:String},canStart:{type:Boolean},errorText:{type:String},disabled:{type:Boolean},rangeS:{type:Number},residual:{attribute:!1},residualLoading:{type:Boolean},residualError:{type:String},draft:{attribute:!1},preview:{attribute:!1},previewLoading:{type:Boolean},previewError:{type:String},previewErrorCode:{type:String},previewReason:{type:String},stale:{type:Boolean},creating:{type:Boolean},createError:{type:String},saved:{attribute:!1},resnap:{type:Boolean},createReady:{type:Boolean}}}static{this.styles=[_,g`
      :host {
        display: block;
        container-type: inline-size;
      }

      /* The left pane is its own 360 px inline-size container, so the cards
         inside it pad at 16 px, not the 24 px a whole-tab host would give. */
      .left {
        container-type: inline-size;
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      @container (min-width: 840px) {
        .panes {
          display: grid;
          grid-template-columns: 360px minmax(0, 1fr);
          gap: 24px;
          align-items: start;
        }
      }

      .right {
        container-type: inline-size;
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      .tab-body {
        margin-top: 32px;
      }
    `]}render(){let r=this.lang??"en";return o`<div class="panes">
      <div class="left">
        <pg-capture-target
          .lang=${r}
          .targets=${this.targets}
          .loading=${this.targetsLoading}
          .error=${this.targetsError}
          .target=${this.target}
          .name=${this.name}
          .targetGone=${this.targetGone}
          .disabled=${this.disabled}
        ></pg-capture-target>
        <pg-live-capture
          .lang=${r}
          .tz=${this.tz}
          .state=${this.state}
          .reasonCode=${this.reasonCode}
          .open=${this.open}
          .maxOpenMin=${this.maxOpenMin}
          .pending=${this.pending}
          .disabled=${this.disabled}
          .canStart=${this.canStart}
          .errorText=${this.errorText}
        ></pg-live-capture>
        <pg-capture-result
          mode="live"
          .lang=${r}
          .tz=${this.tz}
          .view=${this.latest}
          .trace=${this.trace}
          .traceLoading=${this.traceLoading}
          .wide=${this.wide}
          .disabled=${this.disabled}
        ></pg-capture-result>
      </div>
      <div class="right">
        <pg-residual-chart
          .lang=${r}
          .tz=${this.tz}
          .rangeS=${this.rangeS}
          .answer=${this.residual}
          .loading=${this.residualLoading}
          .error=${this.residualError}
          .draft=${this.draft}
          .snapped=${this.preview}
          .previewReason=${this.previewReason}
          .previewPending=${this.previewLoading}
          .previewError=${this.previewError}
          .previewErrorCode=${this.previewErrorCode}
        ></pg-residual-chart>
        <pg-capture-result
          mode="preview"
          .lang=${r}
          .tz=${this.tz}
          .wide=${this.wide}
          .preview=${this.preview}
          .previewLoading=${this.previewLoading}
          .stale=${this.stale}
          .creating=${this.creating}
          .createError=${this.createError}
          .saved=${this.saved}
          .resnap=${this.resnap}
          .createReady=${this.createReady}
        ></pg-capture-result>
      </div>
    </div>`}};customElements.get("pg-capture-tab")||customElements.define("pg-capture-tab",mr);function Ma(){let a=document.activeElement;for(;a?.shadowRoot?.activeElement;)a=a.shadowRoot.activeElement;return a}var $=class extends f{constructor(){super(...arguments);this._opener=null;this._onCancel=e=>{if(!St(this.pending,"escape")){e.preventDefault();return}this._cancel()};this._onBackdrop=e=>{let t=this._dialogEl;if(t===null||e.target!==t)return;let n=t.getBoundingClientRect();e.clientX>=n.left&&e.clientX<=n.right&&e.clientY>=n.top&&e.clientY<=n.bottom||St(this.pending,"backdrop")&&this._cancel()}}static{this.properties={lang:{type:String},dialogKind:{type:String},heading:{type:String},pending:{type:Boolean},errorText:{type:String}}}static{this.styles=[_,ue,g`
      dialog {
        box-sizing: border-box;
        width: min(480px, calc(100vw - 32px));
        max-height: calc(100dvh - 32px);
        overflow: auto;
        margin: auto;
        padding: 24px;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        color: var(--pg-text);
      }

      dialog::backdrop {
        background: var(--pg-scrim);
      }

      .title {
        margin: 0 0 16px;
      }

      .alert {
        margin: 0 0 16px;
        color: var(--pg-danger);
      }

      .footer {
        display: flex;
        justify-content: flex-end;
        gap: 8px;
        margin-top: 24px;
      }

      @media (max-width: 479px) {
        .footer {
          flex-direction: column;
        }

        .footer pg-button {
          flex: 1 1 auto;
        }
      }
    `]}submitDetail(){return null}submitVariant(){return"filled"}cancelVariant(){return"text"}submitDisabled(){return!1}submitVisible(){return!0}cancelLabelKey(){return`${this.dialogKind}.cancel`}get _dialogEl(){return this.renderRoot.querySelector("dialog")}open(){this._opener=Ma();let e=this._dialogEl;e&&!e.open&&e.showModal()}close(){this._finish()}submit(){this.pending||this.dispatchEvent(new CustomEvent("pg-submit",{detail:this.submitDetail(),bubbles:!0,composed:!0}))}_finish(){let e=this._dialogEl;e?.open&&e.close(),this._opener?.isConnected&&this._opener.focus()}_cancel(){this.dispatchEvent(new CustomEvent("pg-cancel",{bubbles:!0,composed:!0})),this._finish()}_cancelLabel(){return i(this.lang,this.cancelLabelKey())}submitLabel(){return i(this.lang,On(this.dialogKind,this.pending))}render(){return o`
      <dialog @cancel=${this._onCancel} @click=${this._onBackdrop}>
        <h2 class="title pg-heading">${this.heading}</h2>
        ${this.renderBody()}
        ${this.errorText?o`<p class="alert pg-body" role="alert">${this.errorText}</p>`:c}
        <div class="footer">
          <pg-button
            variant=${this.cancelVariant()}
            .label=${this._cancelLabel()}
            .disabled=${this.pending}
            @click=${()=>this._cancel()}
          ></pg-button>
          ${this.submitVisible()?o`<pg-button
                variant=${this.submitVariant()}
                .label=${this.submitLabel()}
                .disabled=${this.pending||this.submitDisabled()}
                @click=${()=>this.submit()}
              ></pg-button>`:c}
        </div>
      </dialog>
    `}};var fr=class extends ${open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}submitVariant(){return"filled-danger"}cancelLabelKey(){return"capdel.cancel"}_focusInitial(){if(Jn!=="cancel")return;this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let r=this.lang??"en";return o`<p class="pg-body">${i(r,"capdel.body")}</p>`}};customElements.get("pg-capture-delete-dialog")||customElements.define("pg-capture-delete-dialog",fr);var vr=class extends ${constructor(){super(...arguments);this._target=null;this._name="";this._serverInvalid=!1;this._onSelect=e=>{let t=e.target.value;if(this._serverInvalid=!1,t==="")this._target=null;else if(t==="new")this._target={kind:"new_device",id:"",name:""};else{let n=t.indexOf(":"),s=t.slice(0,n),l=t.slice(n+1);(s==="candidate"||s==="device")&&(this._target={kind:s,id:l,name:""})}this.requestUpdate()};this._onName=e=>{this._name=e.target.value,this._serverInvalid&&(this._serverInvalid=!1),this.requestUpdate()}}static{this.properties={...$.properties,targets:{attribute:!1},initialTarget:{attribute:!1},initialName:{type:String}}}open(){this._serverInvalid=!1,this._target=this.initialTarget??null,this._name=this.initialName??"",this.requestUpdate(),super.open(),this.updateComplete.then(()=>this._focusSelect())}showNameInvalid(){this._serverInvalid=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusName())}submitDetail(){return{target:this._target,name:this._name}}_value(){let e=this._target;return e===null?"":e.kind==="new_device"?"new":`${e.kind}:${e.id}`}_focusSelect(){this.renderRoot.querySelector("select")?.focus()}_focusName(){let e=this.renderRoot.querySelector("input");e?.focus(),e?.select()}_renderTargets(e){let t=this.targets?.candidates??[],n=this.targets?.devices??[],s=this._value();return o`<select
      id="capre-target"
      .value=${s}
      ?disabled=${this.pending}
      @change=${this._onSelect}
    >
      <option value="" disabled selected=${s===""?"":c}>
        ${i(e,"cap.target.choose")}
      </option>
      <option value="new">${i(e,"cap.target.new")}</option>
      ${t.length>0?o`<optgroup label=${i(e,"group.candidates")}>
            ${t.map(l=>o`<option value=${`candidate:${l.id}`}>
                ${l.name??i(e,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:c}
      ${n.length>0?o`<optgroup label=${i(e,"group.devices")}>
            ${n.map(l=>o`<option value=${`device:${l.id}`}>
                ${l.name??i(e,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:c}
    </select>`}renderBody(){let e=this.lang??"en",t=this._target?.kind==="new_device";return o`
      <p class="pg-body">${i(e,"capre.body")}</p>
      <div class="field-row">
        <label class="pg-term" for="capre-target"
          >${i(e,"cap.target.field")}</label
        >
        ${this._renderTargets(e)}
      </div>
      ${t?o`<div class="field-row">
            <label class="pg-term" for="capre-name"
              >${i(e,"confirm.field")}</label
            >
            <input
              id="capre-name"
              type="text"
              .value=${this._name}
              ?disabled=${this.pending}
              aria-invalid=${this._serverInvalid?"true":c}
              aria-describedby="capre-name-slot"
              @input=${this._onName}
            />
            <span
              id="capre-name-slot"
              class="pg-label ${this._serverInvalid?"field-error":"field-hint"}"
            >
              ${this._serverInvalid?i(e,"name.invalid"):c}
            </span>
          </div>`:c}
    `}};customElements.get("pg-capture-reassign-dialog")||customElements.define("pg-capture-reassign-dialog",vr);var _r=class extends ${constructor(){super(...arguments);this._value="";this._serverInvalid=!1;this._onInput=e=>{this._value=e.target.value,this._serverInvalid&&(this._serverInvalid=!1),this.requestUpdate()};this._onKeydown=e=>{e.key==="Enter"&&(e.preventDefault(),this.submit())}}static{this.properties={...$.properties,initialName:{attribute:!1},firstLabel:{type:String}}}open(){this._serverInvalid=!1,this._value=this.initialName??"",super.open(),this.updateComplete.then(()=>this._focusField())}showNameInvalid(){this._serverInvalid=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusField())}submitDetail(){return{name:this._value}}_focusField(){let e=this.renderRoot.querySelector("input");e&&(e.focus(),e.select())}renderBody(){let e=this.lang??"en",t=this._serverInvalid,n=!t&&Ge(this._value);return o`
      <div class="field-row">
        <label class="pg-label" for="rename-name"
          >${i(e,"rename.field")}</label
        >
        <input
          id="rename-name"
          type="text"
          .value=${this._value}
          ?disabled=${this.pending}
          aria-invalid=${t?"true":c}
          aria-describedby="rename-name-slot"
          @input=${this._onInput}
          @keydown=${this._onKeydown}
        />
        <span
          id="rename-name-slot"
          class="pg-label ${t?"field-error":"field-hint"}"
        >
          ${t||n?i(e,"name.invalid"):c}
        </span>
      </div>
      ${this.firstLabel?o`<p class="pg-label first-seen">
            ${i(e,"rename.first_seen",{label:this.firstLabel})}
          </p>`:c}
    `}};customElements.get("pg-rename-dialog")||customElements.define("pg-rename-dialog",_r);var br=class extends ${constructor(){super(...arguments);this._value="";this._override=!1;this._serverInvalid=!1;this._gateShown=!1;this._onInput=e=>{this._value=e.target.value,this._serverInvalid&&(this._serverInvalid=!1),this.requestUpdate()};this._onOverride=e=>{this._override=e.target.checked};this._onKeydown=e=>{e.key==="Enter"&&(e.preventDefault(),this.submit())}}static{this.properties={...$.properties,initialName:{attribute:!1},status:{type:String},gate:{attribute:!1}}}open(){this._serverInvalid=!1,this._override=!1,this._gateShown=!1,this._value=this.initialName??"",super.open(),this.updateComplete.then(()=>this._focusField())}showNameInvalid(){this._serverInvalid=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusField())}showGate(){this._gateShown=!0,this.requestUpdate()}submitDetail(){return{name:this._value,override:this._override}}_focusField(){let e=this.renderRoot.querySelector("input[type='text']");e&&(e.focus(),e.select())}static{this.styles=[...$.styles,g`
      .warning {
        margin: 8px 0 16px;
        color: var(--pg-text);
      }

      .anyway-row {
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        margin-bottom: 8px;
        cursor: pointer;
      }
    `]}renderBody(){let e=this.lang??"en",t=this.status==="preview"||this.status==="capture_preview",n=this.gate??null,s=n!==null||this._gateShown,l=this._serverInvalid,d=!l&&Ge(this._value);return o`
      <p class="pg-body">${i(e,"confirm.body")}</p>
      ${n?o`<p class="warning pg-body">
            ${i(e,"confirm.warn_gate",{runs:k(e,"runs_captured",n.n),required:n.required})}
          </p>`:t?o`<p class="warning pg-body">${i(e,"confirm.warn_preview")}</p>`:c}
      <div class="field-row">
        <label class="pg-label" for="confirm-name"
          >${i(e,"confirm.field")}</label
        >
        <input
          id="confirm-name"
          type="text"
          .value=${this._value}
          ?disabled=${this.pending}
          aria-invalid=${l?"true":c}
          aria-describedby="confirm-name-slot"
          @input=${this._onInput}
          @keydown=${this._onKeydown}
        />
        <span
          id="confirm-name-slot"
          class="pg-label ${l?"field-error":"field-hint"}"
        >
          ${l||d?i(e,"name.invalid"):c}
        </span>
      </div>
      ${s?o`<label class="anyway-row">
            <input
              type="checkbox"
              .checked=${this._override}
              ?disabled=${this.pending}
              @change=${this._onOverride}
            />
            <span class="pg-body">${i(e,"confirm.anyway")}</span>
          </label>`:c}
    `}};customElements.get("pg-confirm-dialog")||customElements.define("pg-confirm-dialog",br);var wr=class extends ${constructor(){super(...arguments);this._ticked=new Set;this._onTick=e=>{let t=e.target,n=t.value;t.checked?this._ticked.add(n):this._ticked.delete(n),this.requestUpdate()}}static{this.properties={...$.properties,rows:{attribute:!1},targetId:{type:String},targetKind:{type:String},replaceNote:{type:Boolean}}}open(){this._ticked=new Set,super.open();let e=(this.rows??[]).length===0;this.updateComplete.then(()=>{e?this._focusCancel():this._focusFirst()})}cancelLabelKey(){return this.targetKind==="device"?"mrg.dev.cancel":"merge.cancel"}cancelVariant(){return this.targetKind==="device"?"outlined":"text"}submitLabel(){return this.targetKind==="device"?i(this.lang,this.pending?"mrg.dev.pending":"mrg.dev.cta"):super.submitLabel()}submitVisible(){return this.targetKind==="device"?(this.rows??[]).length>0:super.submitVisible()}submitDetail(){return{sources:this._resolvedSources()}}submitDisabled(){return this._resolvedSources().length===0}_resolvedSources(){return Wn(this.rows??[],[...this._ticked],this.targetId)}_focusFirst(){this.renderRoot.querySelector("input[type='checkbox']")?.focus()}_focusCancel(){let e=this.renderRoot.querySelector(".footer pg-button");(e?.shadowRoot?.querySelector("button")??e)?.focus()}_meta(e,t){let n=i(e,"common.na");if(t.share_train===null||t.share_train===void 0)return n;let s=re(e,t.share_train)??n;return i(e,"row.share",{pct:s})}static{this.styles=[...$.styles,g`
      .group-label {
        display: block;
        margin: 16px 0 8px;
        color: var(--pg-text);
      }

      .list {
        display: flex;
        flex-direction: column;
        max-height: 352px;
        overflow-y: auto;
        border: 1px solid var(--pg-divider);
        border-radius: 8px;
      }

      .row {
        position: relative;
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        padding: 8px 12px;
        cursor: pointer;
      }

      .row + .row {
        border-top: 1px solid var(--pg-divider);
      }

      /* A native checkbox keeps its semantics and keyboard behaviour; its hit
         target is the full 44 px row, while the .mark span draws the small box
         the row shows (the pg-compare-dialog / pg-merge-device-dialog pattern,
         UI-SPEC item 46). The label wraps both, so the whole row remains
         clickable. */
      .row input {
        position: absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        inline-size: 44px;
        block-size: 44px;
        margin: 0;
        opacity: 0;
        cursor: pointer;
      }

      .mark {
        flex: 0 0 auto;
        box-sizing: border-box;
        inline-size: 18px;
        block-size: 18px;
        border: 1px solid var(--pg-control-border);
        border-radius: 4px;
        background: var(--pg-surface);
      }

      .row input:checked ~ .mark {
        border-color: var(--pg-accent);
        background: var(--pg-accent);
        box-shadow: inset 0 0 0 3px var(--pg-surface);
      }

      .row input:focus-visible ~ .mark {
        outline: 2px solid var(--pg-accent);
        outline-offset: 2px;
      }

      .meta-wrap {
        display: flex;
        flex-direction: column;
        gap: 4px;
        min-width: 0;
      }

      .name {
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        color: var(--pg-text-2);
      }

      .helper {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      /* S25: the replace note (a Label line, 8 px above the field) and the
         empty-state body that stands in for the list, field and submit. */
      .replace {
        margin: 8px 0;
        color: var(--pg-text-2);
      }

      .empty {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `]}renderBody(){let e=this.lang??"en",t=this.targetKind==="device",n=this.rows??[],s=t&&n.length===0,l=t?"mrg.dev.body":"merge.body",d=t?"mrg.dev.field":"merge.field",p=this._resolvedSources().length===0;return o`
      <p class="pg-body">${i(e,l)}</p>
      ${t&&this.replaceNote?o`<p class="replace pg-label">${i(e,"mrg.dev.replace_note")}</p>`:c}
      ${s?o`<p class="empty pg-body">${i(e,"mrg.dev.none")}</p>`:o`
            <p class="group-label pg-label" id="merge-field">
              ${i(e,d)}
            </p>
            <div class="list" role="group" aria-labelledby="merge-field">
              ${n.map(u=>o`<label class="row">
                  <input
                    type="checkbox"
                    .value=${u.signature_id}
                    ?checked=${this._ticked.has(u.signature_id)}
                    ?disabled=${this.pending}
                    @change=${this._onTick}
                  />
                  <span class="mark" aria-hidden="true"></span>
                  <span class="meta-wrap">
                    <span class="name pg-body"
                      >${u.name??i(e,"candidate.unnamed")}</span
                    >
                    <span class="meta pg-label">${this._meta(e,u)}</span>
                  </span>
                </label>`)}
            </div>
            ${p?o`<p class="helper pg-label">${i(e,"merge.none_selected")}</p>`:c}
          `}
    `}};customElements.get("pg-merge-dialog")||customElements.define("pg-merge-dialog",wr);var yr=class a extends ${constructor(){super(...arguments);this._pick=null;this._group=`merge-device-${a._seq+=1}`;this._onPick=e=>{let t=e.target;this._pick=(this.targets??[]).find(n=>n.uuid===t.value)??null,this.requestUpdate()}}static{this.properties={...$.properties,targets:{attribute:!1}}}static{this._seq=0}open(){this._pick=null,super.open();let e=(this.targets??[]).length===0;this.updateComplete.then(()=>{e?this._focusCancel():this._focusFirst()})}cancelLabelKey(){return"mrg.cand.cancel"}cancelVariant(){return"outlined"}submitLabel(){return i(this.lang,this.pending?"mrg.cand.pending":"mrg.cand.cta")}submitVisible(){return(this.targets??[]).length>0}submitDisabled(){return this._pick===null}submitDetail(){return{target:this._pick}}_focusFirst(){this.renderRoot.querySelector("input[type='radio']")?.focus()}_focusCancel(){let e=this.renderRoot.querySelector(".footer pg-button");(e?.shadowRoot?.querySelector("button")??e)?.focus()}_meta(e,t){let n=i(e,"common.na"),s=t.unvalidated?i(e,"dev.chip.unvalidated"):t.via==="plug_session"?i(e,"dev.chip.validated_session"):t.via==="class_holdout"?i(e,"dev.chip.validated_class"):n;return t.merge_pending?`${s} · ${i(e,"chip.merge_pending")}`:s}static{this.styles=[...$.styles,g`
      .group-label {
        display: block;
        margin: 16px 0 8px;
        color: var(--pg-text);
      }

      .list {
        display: flex;
        flex-direction: column;
        max-height: 352px;
        overflow-y: auto;
        border: 1px solid var(--pg-divider);
        border-radius: 8px;
      }

      .row {
        position: relative;
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        padding: 8px 12px;
        cursor: pointer;
      }

      .row + .row {
        border-top: 1px solid var(--pg-divider);
      }

      /* A native radio keeps its semantics and keyboard behaviour; its hit target
         is the full 44 px, while the .mark span draws the small radio the
         UI-SPEC describes, tinted with the accent (as pg-compare-dialog). */
      .pick {
        position: absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        inline-size: 44px;
        block-size: 44px;
        margin: 0;
        opacity: 0;
        cursor: pointer;
      }

      .mark {
        flex: 0 0 auto;
        box-sizing: border-box;
        inline-size: 18px;
        block-size: 18px;
        border: 1px solid var(--pg-control-border);
        border-radius: 50%;
        background: var(--pg-surface);
      }

      .pick:checked ~ .mark {
        border-color: var(--pg-accent);
        background: var(--pg-accent);
        box-shadow: inset 0 0 0 3px var(--pg-surface);
      }

      .pick:focus-visible ~ .mark {
        outline: 2px solid var(--pg-accent);
        outline-offset: 2px;
      }

      .meta-wrap {
        display: flex;
        flex-direction: column;
        gap: 4px;
        min-width: 0;
      }

      .name {
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        color: var(--pg-text-2);
      }

      .replace,
      .helper {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .empty {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `]}renderBody(){let e=this.lang??"en",t=this.targets??[];return t.length===0?o`<p class="pg-body">${i(e,"mrg.cand.body")}</p>
        <p class="empty pg-body">${i(e,"mrg.cand.none")}</p>`:o`
      <p class="pg-body">${i(e,"mrg.cand.body")}</p>
      <p class="group-label pg-label" id="merge-device-field">
        ${i(e,"mrg.cand.field")}
      </p>
      <div class="list" role="radiogroup" aria-labelledby="merge-device-field">
        ${t.map(n=>o`<label class="row">
            <input
              type="radio"
              class="pick"
              name=${this._group}
              aria-label=${n.name??i(e,"candidate.unnamed")}
              .value=${n.uuid}
              ?checked=${this._pick?.uuid===n.uuid}
              ?disabled=${this.pending}
              @change=${this._onPick}
            />
            <span class="mark" aria-hidden="true"></span>
            <span class="meta-wrap">
              <span class="name pg-body"
                >${n.name??i(e,"candidate.unnamed")}</span
              >
              <span class="meta pg-label">${this._meta(e,n)}</span>
            </span>
          </label>`)}
      </div>
      ${this._pick?.merge_pending?o`<p class="replace pg-label">${i(e,"mrg.dev.replace_note")}</p>`:c}
      ${this._pick===null?o`<p class="helper pg-label">${i(e,"mrg.cand.none_selected")}</p>`:c}
    `}};customElements.get("pg-merge-device-dialog")||customElements.define("pg-merge-device-dialog",yr);var xr=class extends ${static{this.styles=[g`
      .title {
        unicode-bidi: isolate;
      }
    `]}open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}cancelVariant(){return"outlined"}cancelLabelKey(){return"mrg.undo.cancel"}submitLabel(){return i(this.lang,this.pending?"mrg.undo.pending":"mrg.undo.cta")}_focusInitial(){this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let r=this.lang??"en";return o`<p class="pg-body">${i(r,"mrg.undo.dialog_body")}</p>`}};customElements.get("pg-merge-undo-dialog")||customElements.define("pg-merge-undo-dialog",xr);var $r=class extends ${open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}submitVariant(){return"filled-danger"}cancelLabelKey(){return"dismiss.cancel"}_focusInitial(){if(jn!=="cancel")return;this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let r=this.lang??"en";return o`<p class="pg-body">${i(r,"dismiss.body")}</p>`}};customElements.get("pg-dismiss-dialog")||customElements.define("pg-dismiss-dialog",$r);var kr=class a extends ${constructor(){super(...arguments);this._choice=null;this._group=`compare-pick-${a._seq+=1}`;this._onPick=e=>{let t=e.target,[n,s]=t.value.split("|");this._choice={kind:n,id:s},this.requestUpdate()}}static{this.properties={...$.properties,candidates:{attribute:!1},devices:{attribute:!1},opener:{attribute:!1}}}static{this._seq=0}open(){this._choice=null,super.open(),this.updateComplete.then(()=>this._focusFirst())}submitDetail(){return{choice:this._choice}}submitLabel(){return i(this.lang,"compare.cta")}cancelLabelKey(){return"compare.cancel"}submitDisabled(){return!Zn(this._choice)}submitVisible(){return this._rows().length>0}_rows(){return Fn(this.candidates??[],this.devices??[],this.opener??{kind:"candidate",id:""})}_focusFirst(){this.renderRoot.querySelector("input[type='radio']")?.focus()}_isChosen(e){return this._choice?.kind===e.kind&&this._choice.id===e.id}_meta(e,t){let n=i(e,t.kind==="device"?"compare.kind_device":"compare.kind_candidate"),s=i(e,t.type==="program"?"kind.program":"kind.switched");return`${n} · ${s}`}_group_block(e,t,n){return n.length===0?c:o`
      <p class="group-label pg-label">${i(e,t)}</p>
      ${n.map(s=>o`<label class="row">
          <input
            type="radio"
            class="pick"
            name=${this._group}
            aria-label=${s.name??i(e,"candidate.unnamed")}
            .value=${`${s.kind}|${s.id}`}
            ?checked=${this._isChosen(s)}
            ?disabled=${this.pending}
            @change=${this._onPick}
          />
          <span class="mark" aria-hidden="true"></span>
          <span class="meta-wrap">
            <span class="name pg-body"
              >${s.name??i(e,"candidate.unnamed")}</span
            >
            <span class="meta pg-label">${this._meta(e,s)}</span>
          </span>
        </label>`)}
    `}static{this.styles=[...$.styles,g`
      .group-label {
        display: block;
        margin: 16px 0 4px;
        color: var(--pg-text);
      }

      .list {
        display: flex;
        flex-direction: column;
        max-height: 352px;
        overflow-y: auto;
        border: 1px solid var(--pg-divider);
        border-radius: 8px;
      }

      .row {
        position: relative;
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        padding: 8px 12px;
        cursor: pointer;
      }

      .row + .row {
        border-top: 1px solid var(--pg-divider);
      }

      /* A native radio keeps its semantics and keyboard behaviour; its hit target
         is the full 44 px (the audit's minimum), while the .mark span draws the
         small radio the UI-SPEC describes, tinted with the accent (the native
         accent-color equivalent). */
      .pick {
        position: absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        inline-size: 44px;
        block-size: 44px;
        margin: 0;
        opacity: 0;
        cursor: pointer;
      }

      .mark {
        flex: 0 0 auto;
        box-sizing: border-box;
        inline-size: 18px;
        block-size: 18px;
        border: 1px solid var(--pg-control-border);
        border-radius: 50%;
        background: var(--pg-surface);
      }

      .pick:checked ~ .mark {
        border-color: var(--pg-accent);
        background: var(--pg-accent);
        box-shadow: inset 0 0 0 3px var(--pg-surface);
      }

      .pick:focus-visible ~ .mark {
        outline: 2px solid var(--pg-accent);
        outline-offset: 2px;
      }

      .meta-wrap {
        display: flex;
        flex-direction: column;
        gap: 4px;
        min-width: 0;
      }

      .name {
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        color: var(--pg-text-2);
      }

      .empty {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }
    `]}renderBody(){let e=this.lang??"en",t=this._rows();return t.length===0?o`<p class="pg-body">${i(e,"compare.body")}</p>
        <p class="empty pg-body">${i(e,"compare.empty")}</p>`:o`
      <p class="pg-body">${i(e,"compare.body")}</p>
      <div class="list" role="radiogroup" aria-label=${i(e,"compare.body")}>
        ${this._group_block(e,"group.candidates",t.filter(n=>n.kind==="candidate"))}
        ${this._group_block(e,"group.devices",t.filter(n=>n.kind==="device"))}
      </div>
    `}};customElements.get("pg-compare-dialog")||customElements.define("pg-compare-dialog",kr);var Sr=5e3,Cr=1e4,Er=class extends f{constructor(){super(...arguments);this._text=null;this._action=null;this._timer=null;this._remaining=Sr;this._startedAt=0;this._hovered=!1;this._focused=!1;this._generation=0;this._onMouseEnter=()=>{this._hovered=!0,this._pause()};this._onMouseLeave=()=>{this._hovered=!1,this._resume()};this._onFocusIn=()=>{this._focused=!0,this._pause()};this._onFocusOut=()=>{this._focused=!1,this._resume()};this._onAction=()=>{let e=this._action;this._dismiss(),e?.onAction()}}static{this.styles=[_,g`
      :host {
        position: fixed;
        inset-inline: 0;
        bottom: 16px;
        z-index: 1;
        display: block;
        pointer-events: none;
      }

      .live {
        display: flex;
        justify-content: center;
        padding-inline: 16px;
      }

      .toast {
        box-sizing: border-box;
        width: 100%;
        max-width: 640px;
        padding: 12px 16px;
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        background: var(--pg-surface);
        box-shadow: var(--pg-shadow);
        color: var(--pg-text);
        font-size: 14px;
        font-weight: 400;
        line-height: 1.5;
        pointer-events: auto;
      }

      /* With an action the toast is a wrapping flex row (UI-SPEC S19). */
      .toast.action {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: flex-end;
        gap: 8px;
        min-height: 44px;
        padding: 4px 8px 4px 16px;
      }

      /* The Undo button never shrinks; when the row wraps it sits at the inline
         end (S19 wrapping rule, review round 2). */
      .toast.action pg-button {
        flex: 0 0 auto;
      }

      .text {
        display: -webkit-box;
        -webkit-line-clamp: 3;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }

      .toast.action .text {
        flex: 1 1 200px;
        align-self: center;
      }
    `]}show(e,t,n){this._text=e,this._action=t??null,this._remaining=n??(t?Cr:Sr),this.requestUpdate();let s=++this._generation;this.updateComplete.then(()=>{if(s!==this._generation)return;let l=this.shadowRoot?.activeElement??null;this._focused=l!==null,!this._hovered&&!this._focused&&this._start()})}_start(){this._timer!==null&&clearTimeout(this._timer),this._startedAt=Date.now(),this._timer=setTimeout(()=>this._dismiss(),this._remaining)}_pause(){this._timer!==null&&(clearTimeout(this._timer),this._timer=null,this._remaining=Math.max(0,this._remaining-(Date.now()-this._startedAt)))}_resume(){this._text!==null&&this._timer===null&&!this._hovered&&!this._focused&&this._start()}_dismiss(){this._generation+=1,this._timer!==null&&(clearTimeout(this._timer),this._timer=null),this._remaining=Sr,this._text=null,this._action=null,this.requestUpdate()}disconnectedCallback(){super.disconnectedCallback(),this._timer!==null&&(clearTimeout(this._timer),this._timer=null)}_content(){return this._text===null?c:this._action!==null?o`<div class="toast action">
        <span class="text pg-body">${this._text}</span>
        <pg-button
          variant="text"
          focus="inset"
          .label=${this._action.label}
          @click=${this._onAction}
        ></pg-button>
      </div>`:o`<div class="toast" tabindex="0">
      <span class="text pg-body">${this._text}</span>
    </div>`}render(){return o`
      <div
        class="live"
        role="status"
        aria-live="polite"
        @mouseenter=${this._onMouseEnter}
        @mouseleave=${this._onMouseLeave}
        @focusin=${this._onFocusIn}
        @focusout=${this._onFocusOut}
      >
        ${this._content()}
      </div>
    `}};customElements.get("pg-toast")||customElements.define("pg-toast",Er);var Dr=class extends ${open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}submitVariant(){return"filled-danger"}cancelLabelKey(){return"occcfm.cancel"}submitLabel(){return i(this.lang,this.pending?"occ.dismiss_pending":"occcfm.cta")}submitDetail(){return{confirm_plug_run:!0}}_focusInitial(){this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let r=this.lang??"en";return o`<p class="pg-body">${i(r,"occcfm.body")}</p>`}};customElements.get("pg-occurrence-dismiss-dialog")||customElements.define("pg-occurrence-dismiss-dialog",Dr);var za=Xr(import.meta.url),Ui=840,qa={pg:"detail"},Lr=class extends f{constructor(){super(...arguments);this._info=null;this._rows=null;this._total=0;this._truncated=!1;this._orphanCount=0;this._loading=!1;this._error=null;this._selected=null;this._wide=!1;this._requested=!1;this._wasConnected=!1;this._observer=null;this._lang="en";this._detail=null;this._detailLoading=!1;this._detailError=null;this._detailRequestedFor=null;this._dialog=null;this._dialogPending=!1;this._dialogError=null;this._dialogTarget=null;this._actionError=null;this._actionPreviousIds=[];this._actionRemovedId="";this._mergeTargets=[];this._mergeHiddenN=0;this._reviewMergeOpen=!1;this._reviewMergePending=!1;this._reviewMergeError=null;this._reviewMergeConflict=!1;this._reviewMergeTarget=null;this._pushedHistory=!1;this._listRequestSeq=0;this._infoRequestSeq=0;this._detailRequestSeq=0;this._tab="review";this._devSelected=null;this._devRequestSeq=0;this._devDetail=null;this._devDetailLoading=!1;this._devDetailError=null;this._devDetailRequestedFor=null;this._devDetailRequestSeq=0;this._devConflict=!1;this._devProposalPending=null;this._devProposalError=null;this._devProposalConflict=!1;this._devMergeOpen=!1;this._devMergePending=!1;this._devMergeError=null;this._devMergeConflict=!1;this._devMergeUuid=null;this._devMergeExpectV=null;this._devMergeCandidates=[];this._undoPending=!1;this._undoError=null;this._undoStale=!1;this._undoBlocked=!1;this._undoUuid=null;this._undoExpectV=null;this._occPendingStart=null;this._occConflict=!1;this._occPendingRestore=null;this._occDialogDetail=null;this._occDialogTarget=null;this._occDialogPending=!1;this._occDialogError=null;this._report=null;this._reportLoading=!1;this._reportError=null;this._reportRequestSeq=0;this._compareOpener=null;this._compareA=null;this._compareB=null;this._compareData=null;this._compareLoading=!1;this._compareError=null;this._compareRequestSeq=0;this._capture=null;this._captureLoading=!1;this._captureError=null;this._capturePending=null;this._captureActionError=null;this._captureTargetGone=!1;this._captureRequestSeq=0;this._capturePoll=null;this._captureVisible=!0;this._captureTrace=null;this._captureTraceLoading=!1;this._captureTraceFor=null;this._captureTraceSeq=0;this._captureDialog=null;this._captureDialogPending=!1;this._captureDialogError=null;this._residualLoading=!1;this._residualError=null;this._residualSeq=0;this._previewSeq=0;this._captureConflict=!1;this._previewErrCode=null;this._onPopState=e=>{if(e.state?.pg!=="detail"&&!this._pushedHistory)return;this._pushedHistory=!1,this._compareA!==null&&this._closeCompare();let t=!1;this._devSelected!==null&&(this._clearDeviceDetail(),this._devSelected=null,t=!0),this._selected!==null&&(this._clearDetail(),this._selected=null,t=!0),t&&this.requestUpdate()};this._openCompare=e=>{this._compareOpener=e,this.requestUpdate(),this.updateComplete.then(()=>this._compareDialogEl()?.open())};this._onCompareAction=()=>{if(this._tab==="devices"){let t=this._devDetail?.device;if(!t)return;this._openCompare({kind:"device",id:t.uuid,name:t.name,type:t.kind==="program"?"program":"switched"});return}let e=this._detail?.candidate;e&&this._openCompare({kind:"candidate",id:e.signature_id,name:e.name,type:e.kind==="program"?"program":"switched"})};this._onCompareCancel=()=>{this._compareOpener=null,this.requestUpdate()};this._onCompareSubmit=e=>{let t=e.detail?.choice,n=this._compareOpener,s=this._compareDialogEl();this._compareOpener=null;let l=t?this._pickFor(t):null;if(n===null||l===null){this.requestUpdate(),this.updateComplete.then(()=>s?.close());return}this._compareA=n,this._compareB=l,this._compareData=null,this._compareError=null,this._compareLoading=!0,this.requestUpdate(),this.updateComplete.then(async()=>{s?.close(),await this._loadCompare()})};this._onCompareReread=()=>{this._loadCompare()};this._onCompareChange=()=>{this._compareA!==null&&this._openCompare(this._compareA)};this._onCloseCompare=()=>{this._closeCompare(),this.requestUpdate()};this._onResidualRange=e=>{let t=Number(e.detail);!Number.isFinite(t)||t===h.residual.rangeS||(h.residual={rangeS:t,endMs:null,answer:h.residual.answer},this._loadResidual())};this._onResidualPage=e=>{let t=Number(e.detail);Number.isFinite(t)&&(h.residual={...h.residual,endMs:t>=Date.now()?null:t},this._loadResidual())};this._onResidualZoom=e=>{let t=Number(e.detail);Number.isFinite(t)&&(h.residual={rangeS:21600,endMs:t>=Date.now()?null:t,answer:h.residual.answer},this._loadResidual())};this._onResidualRetry=()=>{this._loadResidual()};this._onDraft=e=>{h.draft=e.detail,this.requestUpdate()};this._onDraftPan=e=>{let t=Number(e.detail);Number.isFinite(t)&&(h.residual={...h.residual,endMs:t>=Date.now()?null:t},this._loadResidual())};this._onPreview=()=>{this._runPreview()};this._onCreate=()=>{this._runCreate()};this._onOpenReview=()=>{this._tab="review",this._loadList(),this.requestUpdate()};this._onVisibility=()=>{this._captureVisible=document.visibilityState!=="hidden",this._captureVisible&&this._tab==="capture"&&this._captureStateValue()==="resolving"&&this._loadCapture()};this._onCaptureTarget=e=>{let t=e.detail;"target"in t&&(h.capture.target=t.target??null,this._captureTargetGone=!1,this._captureActionError=null),"name"in t&&(h.capture.newName=t.name??""),this.requestUpdate()};this._onCaptureStart=()=>{this._captureAction("start")};this._onCaptureStop=()=>{this._captureAction("stop")};this._onCaptureCancel=()=>{this._captureAction("cancel")};this._onCaptureCheck=()=>{this._captureLoading||this._loadCapture()};this._onCaptureDelete=()=>{this._openCaptureDialog("capdel")};this._onCaptureReassign=()=>{this._openCaptureDialog("capre")};this._onCaptureDialogCancel=()=>{this._captureDialog=null,this._captureDialogError=null,this.requestUpdate()};this._onRetryDeviceDetail=()=>{this._devDetailLoading||(this._devDetailError=null,this._devDetailRequestedFor=null,this._ensureDeviceDetail())};this._onReload=()=>{location.reload()};this._onRefresh=()=>{if(this._loadInfo(),this._comparing){this._loadCompare();return}if(this._tab==="devices"){this._devDetailRequestedFor=null,this._loadDevices(),this._loadReport();return}if(this._tab==="capture"){this._captureActionError=null,this._loadCapture(),this._loadResidual();return}this._loadList(!0),this._detailEl()?.refreshTraces()};this._onTab=e=>{let t=e.detail;t!=="review"&&t!=="capture"&&t!=="devices"||t!==this._tab&&(this._pushedHistory&&this._leaveNarrowDetail(),this._comparing&&this._closeCompare(),this._tab=t,this._devProposalConflict=!1,this._occConflict=!1,t==="devices"?this._ensureDeviceDetail():t==="capture"&&(this._loadCapture(),this._loadResidual()),this.requestUpdate())};this._onDeviceSelect=e=>{let t=e.detail;typeof t!="string"||!t||t===this._devSelected||(this._comparing&&this._closeCompare(),this._devConflict=!1,this._devProposalConflict=!1,this._devProposalPending=null,this._devProposalError=null,this._clearDeviceDetail(),this._devSelected=t,this._wide||this._pushDetailHistory(),this._ensureDeviceDetail(),this.requestUpdate())};this._onProposalAccept=()=>{this._submitProposal("accept")};this._onProposalDiscard=()=>{this._submitProposal("discard")};this._onProposalReload=()=>{this._devProposalConflict=!1,this._devProposalError=null,this._devDetailRequestedFor=null,this._loadDevices().then(()=>{this.updateComplete.then(()=>{this._devSelected!==null?this._focusDeviceName():this._focusDeviceList()})})};this._onMergeDeviceOpen=()=>{let e=this._devDetail;e!==null&&(this._devMergeUuid=e.device.uuid,this._devMergeExpectV=e.active_v,this._devMergeCandidates=e.merge_candidates??[],this._devMergeOpen=!0,this._devMergePending=!1,this._devMergeError=null,this._devMergeConflict=!1,this.requestUpdate(),this.updateComplete.then(()=>this._devMergeDialogEl()?.open()))};this._onDevMergeCancel=()=>{this._devMergeOpen=!1,this._devMergeError=null,this.requestUpdate()};this._onDevMergeSubmit=async e=>{let t=e.detail;if(this._devMergePending)return;let n=this._devMergeUuid,s=this._devMergeExpectV,l=this._devMergeDialogEl();if(n===null||s===null){this._devMergeOpen=!1,this._devMergeConflict=!0,this.requestUpdate(),this.updateComplete.then(()=>l?.close());return}let d=t.sources??[];this._devMergePending=!0,this._devMergeError=null,this._devMergeConflict=!1,this.requestUpdate();try{if(await bt(this.hass,n,s,d),this._devSelected!==n)return;this._devMergePending=!1,this._devMergeOpen=!1,this._showMergeStartedToast(d),this.requestUpdate(),this.updateComplete.then(()=>{l?.close(),this._focusMergeDeviceButton()}),this._devDetailRequestedFor=null,await this._loadDevices()}catch(p){if(this._devSelected!==n)return;this._devMergePending=!1;let u=P(p);u==="conflict"?(this._devMergeOpen=!1,this._devMergeConflict=!0,this._devMergeError=null,this.requestUpdate(),this.updateComplete.then(()=>{l?.close(),this._focusDevMergeBanner()})):(this._devMergeError=i(this._lang,"error.generic",{code:u}),this.requestUpdate())}};this._onDeviceMergeReload=()=>{this._devMergeConflict=!1,this._devMergeError=null,this._devDetailRequestedFor=null,this._loadDevices().then(()=>{this.updateComplete.then(()=>{this._devSelected!==null?this._focusDeviceName():this._focusDeviceList()})})};this._onMergeUndoOpen=()=>{let e=this._devDetail,t=e?.merge_undo??null;e===null||t===null||t.state!=="available"||typeof t.expect_v!="number"||this.hass.connected!==!0||(this._undoUuid=e.device.uuid,this._undoExpectV=t.expect_v,this._undoPending=!1,this._undoError=null,this._undoStale=!1,this._undoBlocked=!1,this.requestUpdate(),this.updateComplete.then(()=>this._mergeUndoDialogEl()?.open()))};this._onMergeUndoCancel=()=>{this._undoPending=!1,this._undoError=null,this.requestUpdate()};this._onMergeUndoSubmit=async()=>{if(this._undoPending)return;let e=this._undoUuid,t=this._undoExpectV,n=this._mergeUndoDialogEl();if(e===null||t===null){this._undoStale=!0,this._undoError=null,this.requestUpdate(),this.updateComplete.then(()=>n?.close());return}this._undoPending=!0,this._undoError=null,this._undoStale=!1,this._undoBlocked=!1,this.requestUpdate();try{if(await hn(this.hass,e,t),this._devSelected!==e)return;this._undoPending=!1;let s=this._devDetail?.device.name??i(this._lang,"candidate.unnamed");this._showToastText(i(this._lang,"toast.mrg_undone",{name:s})),this._devDetailRequestedFor=null,this.updateComplete.then(()=>n?.close()),await this._loadDevices(),this.updateComplete.then(()=>this._focusDeviceName())}catch(s){if(this._devSelected!==e)return;this._undoPending=!1;let l=P(s);l==="conflict"?(this._undoStale=!0,this._undoError=null,this.requestUpdate(),this.updateComplete.then(()=>{n?.close(),this._focusMergeUndoBanner()})):l==="merge_undo_blocked"?(this._undoBlocked=!0,this._undoError=null,this.requestUpdate(),this.updateComplete.then(()=>{n?.close(),this._focusMergeUndoBanner()})):(this._undoError=i(this._lang,"error.generic",{code:l}),this.requestUpdate())}};this._onMergeUndoReload=()=>{this._undoStale=!1,this._undoBlocked=!1,this._undoError=null,this._devDetailRequestedFor=null,this._loadDevices().then(()=>{this.updateComplete.then(()=>{this._devSelected!==null?this._focusDeviceName():this._focusDeviceList()})})};this._onReviewMergeDeviceOpen=()=>{let e=this._detail?.candidate??null;e!==null&&(this._reviewMergeTarget=e,this._reviewMergeOpen=!0,this._reviewMergePending=!1,this._reviewMergeError=null,this._reviewMergeConflict=!1,this.requestUpdate(),this.updateComplete.then(()=>this._reviewMergeDialogEl()?.open()))};this._onReviewMergeCancel=()=>{this._reviewMergeOpen=!1,this._reviewMergeError=null,this.requestUpdate()};this._onReviewMergeSubmit=async e=>{let t=e.detail?.target??null,n=this._reviewMergeTarget;if(this._reviewMergePending)return;let s=this._reviewMergeDialogEl();if(n===null||t===null){this._reviewMergeOpen=!1,this._reviewMergeConflict=!0,this.requestUpdate(),this.updateComplete.then(()=>s?.close());return}this._reviewMergePending=!0,this._reviewMergeError=null,this._reviewMergeConflict=!1,this._actionError=null,this._actionPreviousIds=(this._rows??[]).map(l=>l.signature_id),this._actionRemovedId=n.signature_id,this.requestUpdate();try{await bt(this.hass,t.uuid,t.expect_v,[{signature_id:n.signature_id,expect:n.expect}]),this._reviewMergePending=!1,this._reviewMergeOpen=!1;let l=n.name||i(this._lang,"candidate.unnamed"),d=t.name||i(this._lang,"candidate.unnamed");this.requestUpdate(),this.updateComplete.then(async()=>{s?.close(),this._showMergeStartedDeviceToast(l,d,t.uuid),await this._loadList(!0)==="ok"&&await this._afterActionApply("merge")})}catch(l){this._reviewMergePending=!1;let d=P(l);d==="conflict"?(this._reviewMergeOpen=!1,this._reviewMergeConflict=!0,this._reviewMergeError=null,this.requestUpdate(),this.updateComplete.then(()=>{s?.close(),this._focusReviewMergeBanner()})):(this._reviewMergeError=i(this._lang,"error.generic",{code:d}),this.requestUpdate())}};this._openDeviceFromToast=e=>{this._tab="devices",this._devConflict=!1,this._devProposalConflict=!1,this._devMergeConflict=!1,this._devSelected=e,this.requestUpdate(),this._loadDevices().then(()=>{this._ensureDeviceDetail(),this.updateComplete.then(()=>this._focusDeviceName())})};this._onReviewMergeReload=()=>{this._reviewMergeConflict=!1,this._reviewMergeError=null,this._onReloadList()};this._onOccurrenceDismiss=e=>{let t=e.detail;if(t.plug_labelled){this._openOccurrenceConfirm(t);return}this._dismissOccurrence(t,!1)};this._onOccDialogSubmit=()=>{this._submitOccurrenceConfirm()};this._onOccDialogCancel=()=>{this._occDialogDetail=null,this._occDialogTarget=null,this._occDialogError=null,this.requestUpdate()};this._onOccurrenceRestore=e=>{let t=e.detail.id;this._restoreFromList(t)};this._onOccurrenceReload=()=>{this._occConflict=!1,this._occPendingStart=null,this._rereadOpenDetail().then(()=>{this.updateComplete.then(()=>{this._occurrenceTarget()!==null?this._focusRunsHeading():this._listEl()?.focusHeading()})})};this._onBannerReload=()=>{if(this._tab==="devices"){this._devConflict=!1,this._devDetailError=null,this._devDetailRequestedFor=null,this._loadDevices();return}if(this._tab==="capture"){this._captureConflict=!1,h.capture={...h.capture,previewError:null,createError:null},this._loadCapture();return}this._onReloadList()};this._onRetryDevices=()=>{this._loadDevices()};this._onRetryReport=()=>{this._loadReport()};this._onSelect=e=>{let t=e.detail;typeof t!="string"||!t||t===this._selected||(this._comparing&&this._closeCompare(),this._clearDetail(),this._selected=t,this._wide||this._pushDetailHistory(),this._ensureDetail(),this.requestUpdate())};this._onBack=()=>{if(this._comparing){this._closeCompare(),this.requestUpdate();return}this._leaveNarrowDetail()};this._onRetryDetail=()=>{this._detailLoading||(this._detailError=null,this._actionError=null,this._detailRequestedFor=null,this._ensureDetail())};this._onReloadList=async()=>{this._detailError=null,this._actionError=null;let e=this._pushedHistory&&!this._wide,t=await this._loadList(!0);if(await this.updateComplete,t!=="ok")return;e&&this._selected===null&&(this._clearDetail(),this.requestUpdate(),history.back());let s=this.renderRoot.querySelector("pg-banner.conflict")?.shadowRoot?.querySelector(".action");if(s){s.focus();return}if(this._selected!==null){this._listEl()?.focusRow(this._selected);return}this._listEl()?.focusHeading()};this._onAction=e=>{let t=e.detail;if(t==="compare"){this._onCompareAction();return}if(t==="merge-device"){this._onReviewMergeDeviceOpen();return}t!=="rename"&&t!=="confirm"&&t!=="merge"&&t!=="dismiss"||(this._dialog=t,this._dialogTarget=this._detail?.candidate??null,this._dialogPending=!1,this._dialogError=null,this.requestUpdate(),this.updateComplete.then(()=>this._dialogEl()?.open()))};this._onDialogCancel=()=>{this._dialog=null,this._dialogTarget=null,this._dialogError=null,this.requestUpdate()};this._onDialogSubmit=async e=>{let t=e.detail,n=this._dialog;if(n===null||this._dialogPending)return;let s=this._dialogTarget;if(!s){let p=this._dialogEl();this._dialog=null,this._dialogTarget=null,this._dialogError=null,this._detailError="conflict",this.requestUpdate(),this.updateComplete.then(()=>p?.close());return}this._dialogPending=!0,this._dialogError=null,this._actionError=null,this._actionPreviousIds=(this._rows??[]).map(p=>p.signature_id),this._actionRemovedId=s.signature_id,this.requestUpdate();let l=null,d;try{n==="rename"?(d=t.name??"",await bn(this.hass,s,t.name??"")):n==="confirm"?(d=t.name??"",await _n(this.hass,s,t.name??"",t.override===!0)):n==="merge"?(d=this._detailName(this._lang),await yn(this.hass,s,t.sources??[])):(d=this._detailName(this._lang),await wn(this.hass,s))}catch(p){l=P(p),d=""}finally{this._dialogPending=!1}this._applyActionOutcome(l,n,d)}}static{this.properties={hass:{attribute:!1},narrow:{type:Boolean},route:{attribute:!1},panel:{attribute:!1}}}static{this.styles=[_,g`
      /* The panel root owns the page frame (UI-SPEC Layout): tokens no longer
         paints it, so the root paints --pg-bg and fills the panel's height. */
      :host {
        display: block;
        height: 100%;
        background: var(--pg-bg);
      }

      .banners {
        display: flex;
        flex-direction: column;
        gap: 8px;
        max-width: 1200px;
        margin: 0 auto;
        box-sizing: border-box;
        padding: 8px 16px 0;
      }

      @container (min-width: 600px) {
        .banners {
          padding-inline: 24px;
        }
      }

      .body {
        display: block;
        container-type: inline-size;
      }

      .content {
        box-sizing: border-box;
        margin: 0 auto;
        max-width: 1200px;
        padding: 16px;
      }

      @container (min-width: 600px) {
        .content {
          padding: 24px;
        }
      }

      @container (min-width: 840px) {
        .content.two-pane {
          display: grid;
          grid-template-columns: 360px minmax(0, 1fr);
          gap: 24px;
          align-items: start;
        }

        .content.two-pane .list-pane {
          position: sticky;
          top: 24px;
          /* The extra 48 px is the tab strip (D-14); Phase 10's value had none. */
          max-height: calc(100dvh - 56px - 48px - 48px);
          overflow-y: auto;
        }
      }

      .state {
        padding: 48px 0;
        text-align: center;
      }

      .state-body {
        max-width: 40em;
        margin: 8px auto 0;
        color: var(--pg-text-2);
      }

      .skeleton {
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .skeleton-row {
        height: 64px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .detail-placeholder {
        height: 64px;
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .detail-error {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
        color: var(--pg-text);
      }

      .visually-hidden {
        position: absolute;
        width: 1px;
        height: 1px;
        margin: -1px;
        padding: 0;
        border: 0;
        clip: rect(0 0 0 0);
        clip-path: inset(50%);
        overflow: hidden;
        white-space: nowrap;
      }
    `]}_setupPanel(){window.addEventListener("popstate",this._onPopState),document.addEventListener("visibilitychange",this._onVisibility);let e=this.renderRoot.querySelector(".body");this._observer||e&&typeof ResizeObserver<"u"&&(this._setWide(e.getBoundingClientRect().width>=Ui),this._observer=new ResizeObserver(t=>{let n=t[0]?.contentRect.width??0;this._setWide(n>=Ui)}),this._observer.observe(e))}_teardownPanel(){this._observer?.disconnect(),this._observer=null,window.removeEventListener("popstate",this._onPopState),document.removeEventListener("visibilitychange",this._onVisibility),this._stopCapturePoll()}connectedCallback(){super.connectedCallback(),this._setupPanel()}firstUpdated(){this._setupPanel()}updated(){this._setupPanel();let e=this.hass?.themes?.darkMode;if(typeof e=="boolean"){let t=e?"dark":"light";this.style.colorScheme!==t&&(this.style.colorScheme=t)}}disconnectedCallback(){super.disconnectedCallback(),this._teardownPanel()}_clearDetail(){this._detail=null,this._detailLoading=!1,this._detailError=null,this._detailRequestedFor=null,this._occPendingStart=null,this._occPendingRestore=null,this._occConflict=!1,this._pushedHistory=!1}_setWide(e){if(e!==this._wide){if(this._wide=e,e){this._pushedHistory=!1,this._selected===null&&this._rows&&this._rows.length>0&&(this._selected=this._rows[0].signature_id,this._ensureDetail());let t=h.devices.rows;this._devSelected===null&&t&&t.length>0&&(this._devSelected=t[0].uuid,this._ensureDeviceDetail())}else this._clearDetail(),this._selected=null,this._clearDeviceDetail(),this._devSelected=null;this.requestUpdate()}}willUpdate(e){if(e.has("hass")&&this.hass){this._lang=Be(this.hass.language),this.setAttribute("lang",this._lang),h.hass=this.hass;let t=this.hass.connected===!0;this._requested?t&&!this._wasConnected&&(this._loadInfo(),this._loadList(),this._loadDevices(),this._loadReport(),this._loadCapture(),this._loadResidual()):(this._requested=!0,this._loadInfo(),this._loadList(),this._loadDevices(),this._loadReport(),this._loadCapture(),this._loadResidual()),this._wasConnected=t}}async _loadInfo(){let e=++this._infoRequestSeq;try{let t=await on(this.hass);if(e!==this._infoRequestSeq)return;this._info=t}catch{if(e!==this._infoRequestSeq)return;this._info=null}this.requestUpdate()}async _loadList(e=!1){let t=++this._listRequestSeq;this._loading=!0,this._error=null,this._actionError=null,this.requestUpdate();try{let n=await fn(this.hass);if(t!==this._listRequestSeq)return"superseded";let s=n.candidates.map(d=>d.signature_id),l=this._selected;return this._rows===null?this._selected=$t(s,this._wide):this._selected=kt(this._selected,s,this._wide).select,l!==null&&l!==this._selected&&this._tab!=="devices"&&this._settleOccurrenceTransients(),this._rows=n.candidates,this._total=n.total,this._truncated=n.truncated,this._orphanCount=n.orphan_count,this._mergeTargets=n.merge_targets??[],this._mergeHiddenN=n.merge_hidden_n??0,this._selected===null?this._clearDetail():(this._detail!==null&&this._detail.candidate.signature_id!==this._selected&&(this._detail=null,this._detailError=null,this._detailRequestedFor=null),e&&(this._detailRequestedFor=null),this._ensureDetail()),"ok"}catch(n){if(t!==this._listRequestSeq)return"superseded";let s=V(n);return Yn(this._rows!==null)==="action_error_banner"?this._actionError=s:this._error=s,"failed"}finally{t===this._listRequestSeq&&(this._loading=!1,this.requestUpdate())}}_ensureDetail(){let e=this._selected;e===null||this._detailRequestedFor===e||(this._detailRequestedFor=e,this._loadDetail(e))}async _loadDetail(e){let t=++this._detailRequestSeq;this._detailLoading=!0,this._detailError=null,this.requestUpdate();try{let n=await vn(this.hass,e);if(t!==this._detailRequestSeq)return;this._selected===e&&(this._detail=n,this._actionError=null)}catch(n){if(t!==this._detailRequestSeq)return;if(this._selected===e){let s=P(n);s==="conflict"?this._detailError=s:this._detail!==null?this._actionError=s:this._detailError=s}}finally{t===this._detailRequestSeq&&(this._detailLoading=!1,this.requestUpdate())}}async _loadDevices(){let e=++this._devRequestSeq,t=h.devices.rows!==null;h.devices={rows:h.devices.rows,loading:!0,error:null},this.requestUpdate();try{let n=await dn(this.hass);if(e!==this._devRequestSeq)return;let s=n.devices.map(d=>d.uuid),l=this._devSelected;t?this._devSelected!==null&&(this._devSelected=kt(this._devSelected,s,this._wide).select):this._devSelected=$t(s,this._wide),h.devices={rows:n.devices,loading:!1,error:null},this._devSelected===null?this._clearDeviceDetail():(t&&l!==null&&l!==this._devSelected&&(this._settleProposalTransients(),this._tab==="devices"&&this._settleOccurrenceTransients()),this._tab==="devices"&&this._ensureDeviceDetail()),t&&l!==null&&l!==this._devSelected&&this.updateComplete.then(()=>this._focusDeviceList())}catch(n){if(e!==this._devRequestSeq)return;h.devices={rows:h.devices.rows,loading:!1,error:V(n)}}this.requestUpdate()}async _loadReport(){let e=++this._reportRequestSeq;this._reportLoading=!0,this._reportError=null,this.requestUpdate();try{let t=await gn(this.hass);if(e!==this._reportRequestSeq)return;this._report=t}catch(t){if(e!==this._reportRequestSeq)return;this._reportError=V(t)}finally{e===this._reportRequestSeq&&(this._reportLoading=!1,this.requestUpdate())}}_candidatePicks(){return(this._rows??[]).map(e=>({kind:"candidate",id:e.signature_id,name:e.name,type:e.kind==="program"?"program":"switched"}))}_devicePicks(){return(h.devices.rows??[]).map(e=>({kind:"device",id:e.uuid,name:e.name,type:e.kind==="program"?"program":"switched"}))}_pickFor(e){return[...this._candidatePicks(),...this._devicePicks()].find(n=>n.kind===e.kind&&n.id===e.id)??null}_compareDialogEl(){return this.renderRoot.querySelector("pg-compare-dialog")}async _loadCompare(){let e=this._compareA,t=this._compareB;if(e===null||t===null)return;let n=++this._compareRequestSeq;this._compareLoading=!0,this._compareError=null,this.requestUpdate();try{let s=await ln(this.hass,{kind:e.kind,id:e.id},{kind:t.kind,id:t.id});if(n!==this._compareRequestSeq)return;this._compareData=s}catch(s){if(n!==this._compareRequestSeq)return;let l=P(s);l==="conflict"?(this._closeCompare(),this._tab==="devices"?this._devConflict=!0:this._detailError="conflict"):this._compareError=l}finally{n===this._compareRequestSeq&&(this._compareLoading=!1,this.requestUpdate())}}_closeCompare(){this._compareOpener=null,this._compareA=null,this._compareB=null,this._compareData=null,this._compareLoading=!1,this._compareError=null}_stubSide(e){return{kind:e.kind,id:e.id,name:e.name,type:e.type,state:"",n_runs:null,step_w:null,dur_s:null,wh_per_run:null,wh_per_day:null,runs_per_day:null,gap_s:null,tod:null,weekdays:[],trace:null}}_compareView(){return this._compareA===null||this._compareB===null?null:{a:this._compareData?.a??this._stubSide(this._compareA),b:this._compareData?.b??this._stubSide(this._compareB),diff:this._compareData?.diff??null,stepComparable:this._compareData?.step_comparable??!0,loading:this._compareLoading,error:this._compareError}}get _comparing(){return this._compareA!==null}_captureStateValue(){if(this._capture?.open)return this._capture.open.state;let e=this._capture?.latest;return e&&(e.state==="failed"||e.state==="cancelled"||e.state==="interrupted")?e.state:"idle"}_captureCanStart(){return this._capture?.open==null&&Mn(h.capture.target,h.capture.newName)}async _loadCapture(){let e=++this._captureRequestSeq;this._captureLoading=!0,this._captureError=null,this.requestUpdate();try{let t=await xn(this.hass);if(e!==this._captureRequestSeq)return;this._capture=t,this._captureConflict=!1,this._reconcileCaptureTarget(t),this._loadCaptureTrace()}catch(t){if(e!==this._captureRequestSeq)return;this._captureError=V(t)}finally{e===this._captureRequestSeq&&(this._captureLoading=!1,this.requestUpdate(),this._scheduleCapturePoll())}}_reconcileCaptureTarget(e){let t=h.capture.target;if(t===null||t.kind==="new_device"){this._captureTargetGone=!1;return}if((t.kind==="candidate"?e.targets.candidates:e.targets.devices).some(s=>s.id===t.id)){this._captureTargetGone=!1;return}h.capture.target=null,this._captureTargetGone=!0}_loadCaptureTrace(){let e=this._capture?.latest??null;if(!(e!==null&&e.rise_ms!==null&&e.fall_ms!==null)||e===null){this._captureTrace=null,this._captureTraceFor=null,this._captureTraceLoading=!1;return}let n=e.capture_id??"";if(n===""){this._captureTrace=null,this._captureTraceFor=null;return}if(n===this._captureTraceFor)return;this._captureTraceFor=n;let s=++this._captureTraceSeq;this._captureTraceLoading=!0,this.requestUpdate(),En(this.hass,n).then(l=>{s===this._captureTraceSeq&&(this._captureTrace=l)}).catch(()=>{s===this._captureTraceSeq&&(this._captureTrace={ok:!0,state:"error",trace:null},this._captureTraceFor=null)}).finally(()=>{s===this._captureTraceSeq&&(this._captureTraceLoading=!1,this.requestUpdate())})}_scheduleCapturePoll(){this._stopCapturePoll(),An(this._capture?.open?.state??null,this.hass.connected===!0,this._captureVisible)&&(this._capturePoll=window.setTimeout(()=>{this._capturePoll=null,this._loadCapture()},1e4))}_stopCapturePoll(){this._capturePoll!==null&&(window.clearTimeout(this._capturePoll),this._capturePoll=null)}async _loadResidual(){let e=h.residual,t=++this._residualSeq;this._residualLoading=!0,this._residualError=null,this.requestUpdate();try{let n=await Ln(this.hass,e.rangeS,e.endMs??void 0);if(t!==this._residualSeq)return;if(n.state==="error"){this._residualError="unknown";return}h.residual={...e,answer:n}}catch(n){if(t!==this._residualSeq)return;this._residualError=V(n)}finally{t===this._residualSeq&&(this._residualLoading=!1,this.requestUpdate())}}_currentPreviewKey(){return xt(h.draft,h.capture.target)}_previewStale(){return zn(h.capture.previewKey,this._currentPreviewKey())}_previewReasonText(){let e=qn(h.capture.target,h.draft,this.hass.connected===!0);return e===null?null:i(this._lang,e)}_createReady(){return Nn(h.capture.preview?.verdict??null,this._previewStale(),h.capture.creating,this.hass.connected===!0,h.capture.target,h.capture.newName)}_captureTargetName(e){return e===null?i(this._lang,"candidate.unnamed"):e.kind==="new_device"?h.capture.newName||i(this._lang,"candidate.unnamed"):(e.kind==="candidate"?this._capture?.targets.candidates:this._capture?.targets.devices)?.find(n=>n.id===e.id)?.name??i(this._lang,"candidate.unnamed")}async _runPreview(){let e=h.capture.target,t=h.draft;if(e===null||t===null||h.capture.previewLoading)return;let n=e.kind==="new_device"?h.capture.newName:e.id,s=++this._previewSeq;h.capture={...h.capture,previewLoading:!0,previewError:null,createError:null,saved:null,resnap:!1},this.requestUpdate();let l=null,d=null;try{l=await Rn(this.hass,t,e.kind,n)}catch(u){d=u}if(s!==this._previewSeq)return;if(h.capture={...h.capture,previewLoading:!1},d!==null){if(this._previewErrCode=null,V(d)==="conflict"){this._captureConflict=!0,this._loadCapture(),this.requestUpdate();return}h.capture={...h.capture,previewError:i(this._lang,"error.generic",{code:P(d)})},this.requestUpdate();return}let p=l;if(!p.ok){let u=Oe(p.refused.code);this._previewErrCode=p.refused.code,h.capture={...h.capture,previewError:u!==null?i(this._lang,u,p.refused.details):i(this._lang,"error.generic",{code:p.refused.code})},this.requestUpdate();return}this._previewErrCode=null,h.capture={...h.capture,preview:p.preview,previewKey:xt(t,e),previewError:null,resnap:!1},this.requestUpdate(),await this.updateComplete,this._focusPreviewHeading()}async _runCreate(){let e=h.capture.target,t=h.draft,n=h.capture.preview;if(e===null||t===null||n===null||h.capture.creating)return;let s=e.kind==="new_device"?h.capture.newName:e.id,l=this._captureTargetName(e);h.capture={...h.capture,creating:!0,createError:null},this.requestUpdate();let d=null,p=null;try{d=await Tn(this.hass,t,e.kind,s,{rise_ms:n.rise_ms,fall_ms:n.fall_ms})}catch(m){p=m}let u=Kn(d,p);if(u.kind==="saved"){h.capture={...h.capture,creating:!1,saved:{name:l},preview:null,previewKey:null,createError:null,resnap:!1},this.requestUpdate(),await this.updateComplete,this.renderRoot.querySelector("pg-toast")?.show(i(this._lang,"toast.capture_created",{name:l})),this._loadCapture(),this._focusSaved();return}if(u.kind==="resnap"){h.capture={...h.capture,creating:!1,preview:u.preview,previewKey:this._currentPreviewKey(),resnap:!0,createError:null},this.requestUpdate(),await this.updateComplete,this._focusResnap();return}if(u.kind==="conflict"){h.capture={...h.capture,creating:!1},this._captureConflict=!0,this._loadCapture(),this.requestUpdate();return}h.capture={...h.capture,creating:!1,createError:i(this._lang,u.key,u.params)},this.requestUpdate()}_previewHeadingEl(){return this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot?.querySelectorAll("pg-capture-result")?.[1]?.shadowRoot?.querySelector("#pg-preview-heading")}_focusPreviewHeading(){let e=this._previewHeadingEl();e&&(e.focus(),e.scrollIntoView({block:"nearest"}))}_focusResnap(){this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot?.querySelectorAll("pg-capture-result")?.[1]?.shadowRoot?.querySelector("#pg-resnap")?.focus()}_focusSaved(){this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot?.querySelectorAll("pg-capture-result")?.[1]?.shadowRoot?.querySelector("#pg-saved")?.focus()}async _captureAction(e){if(this._capturePending!==null)return;this._captureActionError=null,this._captureTargetGone=!1,(e==="start"||e==="stop")&&(this._capturePending=e),this.requestUpdate();let t;try{if(e==="start"){let n=h.capture.target;if(n===null)return;let s=n.kind==="new_device"?h.capture.newName:n.id;t=await $n(this.hass,n.kind,s)}else e==="stop"?t=await kn(this.hass,this._capture?.open?.capture_id):t=await Sn(this.hass,this._capture?.open?.capture_id)}catch(n){t={ok:!1,refused:{code:P(n),details:{}}}}finally{this._capturePending=null}this._applyCaptureResult(t)}_applyCaptureResult(e){if(e.ok){this._captureActionError=null,this._loadCapture();return}let t=e.refused.code,n=Oe(t);this._captureActionError=n!==null?i(this._lang,n,e.refused.details):i(this._lang,"error.generic",{code:t}),this.requestUpdate()}_captureDialogEl(){return this._captureDialog==="capdel"?this.renderRoot.querySelector("pg-capture-delete-dialog"):this._captureDialog==="capre"?this.renderRoot.querySelector("pg-capture-reassign-dialog"):null}_openCaptureDialog(e){this._captureDialog=e,this._captureDialogPending=!1,this._captureDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>this._captureDialogEl()?.open())}_reassignToastName(e,t){return e===null?"":e.kind==="new_device"?t:(e.kind==="candidate"?this._capture?.targets.candidates:this._capture?.targets.devices)?.find(s=>s.id===e.id)?.name??""}async _onCaptureDialogSubmit(e){let t=e.detail,n=this._captureDialog,s=this._capture?.latest?.capture_id??null;if(n===null||s===null||this._captureDialogPending)return;this._captureDialogPending=!0,this._captureDialogError=null,this.requestUpdate();let l,d="";try{if(n==="capdel")l=await Cn(this.hass,s);else{let p=t.target??null,u=t.name??"";if(d=this._reassignToastName(p,u),p===null)l={ok:!1,refused:{code:"invalid_request",details:{}}};else{let m=p.kind==="new_device"?u:p.id;l=await Dn(this.hass,s,p.kind,m)}}}catch(p){l={ok:!1,refused:{code:P(p),details:{}}}}finally{this._captureDialogPending=!1}this._applyCaptureDialogResult(n,l,d)}_applyCaptureDialogResult(e,t,n){let s=this._captureDialogEl();if(t.ok){this._captureDialog=null,this._captureDialogError=null,this._captureActionError=null,this.requestUpdate(),this.updateComplete.then(()=>{s?.close();let d=e;this.renderRoot.querySelector("pg-toast")?.show(i(this._lang,Et(d),{name:n||i(this._lang,"candidate.unnamed")})),this._loadCapture(),this._focusAfterCapture(e)});return}let l=t.refused.code;if(l==="name_invalid"){this._captureDialogError=null,s?.showNameInvalid?.(),this.requestUpdate();return}if(l==="target_unknown"||l==="target_ambiguous"||l==="not_found"||l==="busy"){this._captureDialog=null,this._captureDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>{s?.close(),this._loadCapture()});return}this._captureDialogError=i(this._lang,"error.generic",{code:l}),this.requestUpdate()}_focusAfterCapture(e){let n=this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot??null;if(e==="capdel"){let m=n?.querySelector("pg-live-capture")?.shadowRoot?.querySelector("h3");m&&(m.setAttribute("tabindex","-1"),m.focus());return}n?.querySelector("pg-capture-result")?.shadowRoot?.querySelectorAll("pg-button")?.[0]?.shadowRoot?.querySelector("button")?.focus()}_clearDeviceDetail(){this._devDetail=null,this._devDetailLoading=!1,this._devDetailError=null,this._devDetailRequestedFor=null,this._devProposalPending=null,this._devProposalError=null,this._devProposalConflict=!1,this._devMergeOpen=!1,this._devMergePending=!1,this._devMergeError=null,this._devMergeConflict=!1,this._devMergeUuid=null,this._devMergeExpectV=null,this._devMergeCandidates=[],this._undoPending=!1,this._undoError=null,this._undoStale=!1,this._undoBlocked=!1,this._undoUuid=null,this._undoExpectV=null,this._occPendingStart=null,this._occPendingRestore=null,this._occConflict=!1,this._pushedHistory=!1}_ensureDeviceDetail(){let e=this._devSelected;e===null||this._devDetailRequestedFor===e||(this._devDetailRequestedFor=e,this._loadDeviceDetail(e))}async _loadDeviceDetail(e){let t=++this._devDetailRequestSeq;this._devDetailLoading=!0,this._devDetailError=null,this.requestUpdate();try{let n=await cn(this.hass,e);if(t!==this._devDetailRequestSeq)return;this._devSelected===e&&(this._devDetail=n,this._devConflict=!1,this._devProposalError=null)}catch(n){if(t!==this._devDetailRequestSeq)return;if(this._devSelected===e){let s=P(n);s==="conflict"?(this._clearDeviceDetail(),this._devSelected=null,this._devConflict=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusDeviceList())):this._devDetail!==null?this._actionError=s:this._devDetailError=s}}finally{t===this._devDetailRequestSeq&&(this._devDetailLoading=!1,this.requestUpdate())}}get _reloadRequired(){return this._info?Yr(this._info,{apiVersion:1,bundleHash:za}):!1}async _submitProposal(e){let t=this._devDetail,n=t?.proposal??null;if(t===null||n===null||this._devProposalPending!==null)return;let s=t.device.uuid,l=n.source;this._devProposalPending=e,this._devProposalError=null,this._devProposalConflict=!1,this.requestUpdate();try{if(e==="accept"?await pn(this.hass,s,n.proposed_at):await un(this.hass,s,n.proposed_at),this._devSelected!==s)return;this._devProposalPending=null,this._devProposalConflict=!1,this._showProposalToast(e,t.device.name,l),this._devDetailRequestedFor=null,await this._loadDevices(),this.updateComplete.then(()=>this._focusDeviceName())}catch(d){if(this._devSelected!==s)return;this._devProposalPending=null;let p=P(d);p==="conflict"?(this._devProposalConflict=!0,this._devProposalError=null,this.requestUpdate(),this.updateComplete.then(()=>this._focusProposalBanner())):(this._devProposalError=p,this.requestUpdate())}}_showProposalToast(e,t,n){let s=n==="merge",l=e==="accept"?s?"toast.mrg_accepted":"toast.prop_accepted":s?"toast.mrg_discarded":"toast.prop_discarded",d=t||i(this._lang,"candidate.unnamed"),p=i(this._lang,l,{name:d});this.renderRoot.querySelector("pg-toast")?.show(p)}_devMergeDialogEl(){return this.renderRoot.querySelector("pg-merge-dialog.merge-device")}_devMergeRows(){return this._devMergeCandidates}_showMergeStartedToast(e){let t=e[0]?.signature_id,s=this._devMergeCandidates.find(d=>d.signature_id===t)?.name||i(this._lang,"candidate.unnamed"),l=i(this._lang,"toast.mrg_started",{name:s});this.renderRoot.querySelector("pg-toast")?.show(l)}_focusMergeDeviceButton(){this._deviceDetailEl()?.focusMergeOpen()}_focusDevMergeBanner(){this.renderRoot.querySelector("pg-banner.dev-merge-stale")?.shadowRoot?.querySelector(".action")?.focus()}_mergeUndoDialogEl(){return this.renderRoot.querySelector("pg-merge-undo-dialog")}_focusMergeUndoBanner(){(this.renderRoot.querySelector("pg-banner.mrg-undo-stale")??this.renderRoot.querySelector("pg-banner.mrg-undo-blocked"))?.shadowRoot?.querySelector(".action")?.focus()}_reviewMergeDialogEl(){return this.renderRoot.querySelector("pg-merge-device-dialog")}_showMergeStartedDeviceToast(e,t,n){let s=i(this._lang,"toast.mrg_started_device",{name:e,device:t}),l={label:i(this._lang,"mrg.open_device"),onAction:()=>this._openDeviceFromToast(n)};this._showActionToast(s,l)}_focusReviewMergeBanner(){this.renderRoot.querySelector("pg-banner.review-merge-stale")?.shadowRoot?.querySelector(".action")?.focus()}_occurrenceTarget(){if(this._tab==="devices"){let t=this._devDetail?.device.uuid;return t?{kind:"device",id:t}:null}let e=this._detail?.candidate.signature_id;return e?{kind:"candidate",id:e}:null}_sameOccurrenceTarget(e){let t=this._occurrenceTarget();return e===null?t===null:t===null||t.kind!==e.kind||t.id!==e.id?!1:(e.kind==="device"?this._devSelected:this._selected)===e.id}_settleOccurrenceTransients(){this._occPendingStart=null,this._occPendingRestore=null,this._occConflict=!1}_settleProposalTransients(){this._devProposalPending=null,this._devProposalError=null,this._devProposalConflict=!1}_occurrenceRows(){let e=this._tab==="devices"?this._devDetail?.evidence:this._detail?.evidence;return e&&e.state==="ready"&&e.data?e.data.occurrences??[]:[]}_occurrenceKeys(){return this._occurrenceRows().map(e=>e.start_ms).filter(e=>typeof e=="number").map(e=>String(e))}_dismissedIds(){let e=this._tab==="devices"?this._devDetail?.evidence:this._detail?.evidence;return e&&e.state==="ready"&&e.data?(e.data.dismissed??[]).map(t=>t.id):[]}_whenText(e){return S(e,this.hass.config.time_zone,this._lang)??i(this._lang,"common.na")}async _dismissOccurrence(e,t){let n=this._occurrenceTarget();if(n===null||this._occPendingStart!==null)return;let s=this._occurrenceKeys();this._occPendingStart=e.start_ms,this._occConflict=!1,this._actionError=null,this.requestUpdate();let l;try{l=await wt(this.hass,n,e.start_ms,t)}catch(d){if(!this._sameOccurrenceTarget(n))return;this._occPendingStart=null;let p=P(d);if(p==="plug_confirm_required"){this._openOccurrenceConfirm(e);return}this._onOccurrenceFailure(p);return}this._sameOccurrenceTarget(n)&&(this._showDismissToast(l,e),this._occPendingStart=null,await this._rereadOpenDetail(),this._tab!=="devices"&&this._detailError!==null&&await this._loadList(!0),await this.updateComplete,this._focusOccurrenceAfterRemoval(e.origin,s,String(e.start_ms)))}_focusOccurrenceAfterRemoval(e,t,n){let s=ei(t,n);e==="tile"?this._focusAfterTileRemoval(s):this._focusAfterRemoval(s)}_showDismissToast(e,t){let n=i(this._lang,ti(e.below_min),{when:this._whenText(t.when_ms)}),s=e.id;this._showActionToast(n,{label:i(this._lang,"occ.undo"),onAction:()=>{this._restoreOccurrence(s)}})}_openOccurrenceConfirm(e){let t=this._occurrenceTarget();t!==null&&(this._occDialogDetail=e,this._occDialogTarget=t,this._occDialogPending=!1,this._occDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>this._occDialogEl()?.open()))}_occDialogEl(){return this.renderRoot.querySelector("pg-occurrence-dismiss-dialog")}async _submitOccurrenceConfirm(){let e=this._occDialogDetail,t=this._occDialogTarget;if(e===null||t===null||this._occDialogPending)return;let n=this._occurrenceKeys();this._occDialogPending=!0,this._occDialogError=null,this.requestUpdate();let s;try{s=await wt(this.hass,t,e.start_ms,!0)}catch(l){if(!this._sameOccurrenceTarget(t))return;this._occDialogPending=!1;let d=P(l);if(d==="conflict"){this._occDialogDetail=null,this._occDialogTarget=null,this.requestUpdate(),this.updateComplete.then(()=>{this._occDialogEl()?.close(),this._onOccurrenceFailure(d)});return}this._occDialogError=i(this._lang,"error.generic",{code:d}),this.requestUpdate();return}this._sameOccurrenceTarget(t)&&(this._occDialogPending=!1,this._occDialogDetail=null,this._occDialogTarget=null,this.requestUpdate(),await this.updateComplete,this._occDialogEl()?.close(),this._showDismissToast(s,e),await this._rereadOpenDetail(),this._tab!=="devices"&&this._detailError!==null&&await this._loadList(!0),await this.updateComplete,this._focusOccurrenceAfterRemoval(e.origin,n,String(e.start_ms)))}_onOccurrenceFailure(e){if(e==="conflict"){this._occConflict=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusOccurrenceBanner());return}this._actionError=e,this.requestUpdate()}async _restoreOccurrence(e){if(this._occPendingRestore!==null)return;let t=this._occurrenceTarget();this._occPendingRestore=e,this._occConflict=!1,this._actionError=null,this.requestUpdate();try{await yt(this.hass,e)}catch(n){if(!this._sameOccurrenceTarget(t))return;this._occPendingRestore=null,this._onOccurrenceFailure(P(n));return}this._sameOccurrenceTarget(t)&&(this._occPendingRestore=null,this._occurrenceTarget()===null&&this._tab!=="devices"?await this._loadList(!0):await this._rereadOpenDetail(),await this.updateComplete,this._focusRunsHeading(),this._showToastText(i(this._lang,"toast.occ_restored")))}async _restoreFromList(e){if(this._occPendingRestore!==null)return;let t=this._occurrenceTarget(),n=this._dismissedIds();this._occPendingRestore=e,this._occConflict=!1,this._actionError=null,this.requestUpdate();try{await yt(this.hass,e)}catch(l){if(!this._sameOccurrenceTarget(t))return;this._occPendingRestore=null,this._onOccurrenceFailure(P(l));return}if(!this._sameOccurrenceTarget(t))return;this._occPendingRestore=null,await this._rereadOpenDetail(),this._tab!=="devices"&&this._detailError!==null&&await this._loadList(!0),await this.updateComplete;let s=n.filter(l=>l!==e);this._focusAfterRestore(ni(n,e,s.length>0)),this._showToastText(i(this._lang,"toast.occ_restored"))}async _rereadOpenDetail(){if(this._tab==="devices"){let t=this._devSelected;t!==null&&(this._devDetailRequestedFor=t,await this._loadDeviceDetail(t));return}let e=this._selected;e!==null&&(this._detailRequestedFor=e,await this._loadDetail(e))}_occurrenceDetailEl(){return this._tab==="devices"?this._deviceDetailEl():this._detailEl()}_focusAfterRemoval(e){let t=this._occurrenceDetailEl();e.kind==="item"?t?.focusRun(Number(e.key)):t?.focusHeading()}_focusAfterTileRemoval(e){let t=this._occurrenceDetailEl();e.kind==="item"?t?.focusTile(Number(e.key)):t?.focusTracesHeading()}_focusAfterRestore(e){let t=this._occurrenceDetailEl();e.kind==="item"?t?.focusRestore(e.key):e.kind==="disclosure"?t?.focusDisclosure():t?.focusHeading()}_focusRunsHeading(){this._occurrenceDetailEl()?.focusHeading()}_focusOccurrenceBanner(){this.renderRoot.querySelector("pg-banner.occ-stale")?.shadowRoot?.querySelector(".action")?.focus()}_showActionToast(e,t){this.renderRoot.querySelector("pg-toast")?.show(e,t,Cr)}_showToastText(e){this.renderRoot.querySelector("pg-toast")?.show(e)}_deviceDetailEl(){return this.renderRoot.querySelector("pg-devices-tab")?.shadowRoot?.querySelector("pg-device-detail")??null}_focusDeviceName(){this._deviceDetailEl()?.focusName()}_focusProposalBanner(){this.renderRoot.querySelector("pg-banner.prop-stale")?.shadowRoot?.querySelector(".action")?.focus()}_pushDetailHistory(){try{history.pushState(qa,"",location.href),this._pushedHistory=!0}catch{this._pushedHistory=!1}}_leaveNarrowDetail(){if(this._pushedHistory){history.back();return}this._clearDetail(),this._selected=null,this._clearDeviceDetail(),this._devSelected=null,this.requestUpdate()}_dialogEl(){return this._devMergeOpen?this.renderRoot.querySelector("pg-merge-dialog.merge-device"):this._dialog==="rename"?this.renderRoot.querySelector("pg-rename-dialog"):this._dialog==="confirm"?this.renderRoot.querySelector("pg-confirm-dialog"):this._dialog==="merge"?this.renderRoot.querySelector("pg-merge-dialog:not(.merge-device)"):this._dialog==="dismiss"?this.renderRoot.querySelector("pg-dismiss-dialog"):null}_detailName(e){return this._detail?.candidate.name??i(e,"candidate.unnamed")}_showToast(e,t){let n=t||i(this._lang,"candidate.unnamed"),s=i(this._lang,Et(e),{name:n});this.renderRoot.querySelector("pg-toast")?.show(s)}_listEl(){return this.renderRoot.querySelector("pg-candidate-list")}_deviceListEl(){return this.renderRoot.querySelector("pg-devices-tab")?.shadowRoot?.querySelector("pg-device-list")??null}_focusDeviceList(){let t=this.renderRoot.querySelector("pg-banner.conflict")?.shadowRoot?.querySelector(".action");if(t){t.focus();return}if(this._devSelected!==null){this._deviceListEl()?.focusRow(this._devSelected);return}this._deviceListEl()?.focusHeading()}_detailEl(){return this.renderRoot.querySelector("pg-candidate-detail")}async _afterActionApply(e){let t=(this._rows??[]).map(d=>d.signature_id),{select:n,backToList:s,focus:l}=Qn(e,{previousIds:this._actionPreviousIds,removedId:this._actionRemovedId,currentIds:t,wide:this._wide});if(s){let d=this._pushedHistory;this._selected=null,this._clearDetail(),this.requestUpdate(),d&&history.back()}else this._selected=n,n===null?this._clearDetail():this._ensureDetail(),this.requestUpdate();await this.updateComplete,this._focusAfter(l,n)}_focusAfter(e,t){if(e==="rename"){this._detailEl()?.focusAction("rename");return}if(e==="heading"){this._listEl()?.focusHeading();return}t!==null&&this._listEl()?.focusRow(t)}_mergeRows(){let e=this._detail?.candidate.signature_id;return(this._rows??[]).filter(t=>t.signature_id!==e)}_applyActionOutcome(e,t,n){let s=Vn(e);if(s.close){let l=this._dialogEl();if(this._dialog=null,this._dialogTarget=null,this._dialogError=null,"refetch"in s){this.requestUpdate(),this.updateComplete.then(async()=>{l?.close(),this._showToast(t,n),await this._loadList(!0)==="ok"&&await this._afterActionApply(t)});return}this._detailError="conflict",this.requestUpdate(),this.updateComplete.then(()=>l?.close());return}if("field"in s){this._dialogError=null,this._dialogEl()?.showNameInvalid?.(),this.requestUpdate();return}if("showGate"in s){this.renderRoot.querySelector("pg-confirm-dialog")?.showGate?.(),this.requestUpdate();return}this._dialogError=s.alert==="error.generic"?i(this._lang,s.alert,{code:s.code}):i(this._lang,s.alert),this.requestUpdate()}_renderLoading(e){return o`
      <section class="state" aria-busy="true">
        <span class="visually-hidden">${i(e,"common.loading")}</span>
        <div class="skeleton" aria-hidden="true">
          ${[0,1,2,3].map(()=>o`<div class="skeleton-row"></div>`)}
        </div>
      </section>
    `}_renderError(e){return o`
      <section class="state">
        <h2 class="pg-heading">${i(e,"error.load_heading")}</h2>
        <p class="state-body pg-body">${i(e,"error.load_body")}</p>
        <pg-button
          variant="text"
          .label=${i(e,"error.retry")}
          @click=${this._onRefresh}
        ></pg-button>
      </section>
    `}_renderNotLoaded(e){return o`
      <section class="state">
        <p class="state-body pg-body">${i(e,"error.not_loaded")}</p>
      </section>
    `}_renderForbidden(e){return o`
      <section class="state">
        <h2 class="pg-heading">${i(e,"forbidden.heading")}</h2>
        <p class="state-body pg-body">${i(e,"forbidden.body")}</p>
      </section>
    `}_renderEmpty(e){return o`
      <section class="state">
        <h2 class="pg-heading">${i(e,"empty.heading")}</h2>
        <p class="state-body pg-body">${i(e,"empty.body")}</p>
        ${this._orphanCount>0?o`<p class="state-body pg-body">
              ${k(e,"orphans",this._orphanCount)}
            </p>`:c}
      </section>
    `}_renderListPane(e,t){return o`
      <div class="list-pane" aria-busy=${t.busy?"true":c}>
        ${t.busy?o`<span class="visually-hidden">${i(e,"common.loading")}</span>`:c}
        <pg-candidate-list
          .lang=${e}
          .rows=${t.rows}
          .total=${this._total}
          .truncated=${this._truncated}
          .selected=${this._selected}
          .mergeHidden=${this._mergeHiddenN}
          @pg-select=${this._onSelect}
        ></pg-candidate-list>
      </div>
    `}_renderDetailLoading(e){return o`
      <div aria-busy="true">
        <span class="visually-hidden">${i(e,"common.loading")}</span>
        <div class="detail-placeholder" aria-hidden="true"></div>
      </div>
    `}_renderDetailError(e){let t=Un(this._detailError??"unknown"),n="error"in t?i(e,t.error.key,{code:t.error.code}):i(e,"banner.conflict");return o`
      <div class="detail-error">
        <p class="pg-body">${n}</p>
        <pg-button
          variant="text"
          .label=${i(e,"error.retry")}
          @click=${this._onRetryDetail}
        ></pg-button>
      </div>
    `}_renderDetail(e){return this._detail!==null?o`<pg-candidate-detail
        .lang=${e}
        .row=${this._detail.candidate}
        .evidence=${this._detail.evidence}
        .tz=${this.hass.config.time_zone}
        .checking=${this._detailLoading}
        .visibleCount=${this._rows?.length??0}
        .mergeTargets=${this._mergeTargets}
        .disabled=${Re({connected:this.hass.connected===!0,pending:this._dialogPending})}
        .pendingStart=${this._occPendingStart}
        .pendingRestoreId=${this._occPendingRestore}
        .offline=${this.hass.connected!==!0}
        @pg-check=${this._onRetryDetail}
        @pg-action=${this._onAction}
        @pg-occurrence-dismiss=${this._onOccurrenceDismiss}
        @pg-occurrence-restore=${this._onOccurrenceRestore}
      ></pg-candidate-detail>`:this._detailError!==null?this._renderDetailError(e):this._renderDetailLoading(e)}_renderCompare(e){let t=this._compareView();return t===null?c:o`<pg-compare
      .lang=${e}
      .tz=${this.hass.config.time_zone}
      .a=${t.a}
      .b=${t.b}
      .diff=${t.diff}
      .stepComparable=${t.stepComparable}
      .loading=${t.loading}
      .error=${t.error}
      .disabled=${Re({connected:this.hass.connected===!0,pending:!1})}
      @pg-change=${this._onCompareChange}
      @pg-close=${this._onCloseCompare}
      @pg-reread=${this._onCompareReread}
    ></pg-compare>`}_renderPopulated(e,t){let n=this._comparing;return this._wide?o`
        ${this._renderListPane(e,t)}
        <section class="detail-pane">
          ${n?this._renderCompare(e):this._selected!==null?this._renderDetail(e):o`<p class="pg-body">${i(e,"detail.empty")}</p>`}
        </section>
      `:n?o`<section class="detail-pane">
        ${this._renderCompare(e)}
      </section>`:this._selected!==null?o`<section class="detail-pane">
        ${this._renderDetail(e)}
      </section>`:this._renderListPane(e,t)}_actionErrorText(e){let t=this._actionError;return t==="not_loaded"?i(e,"error.not_loaded"):i(e,"error.generic",{code:t??"unknown"})}_renderBanner(e,t){switch(e){case"reload_required":return o`<pg-banner
          class="reload-required"
          variant="info"
          .text=${i(t,"banner.reload_required")}
          .actionLabel=${i(t,"banner.reload_action")}
          @pg-action=${this._onReload}
        ></pg-banner>`;case"offline":return o`<pg-banner
          class="offline"
          variant="info"
          .text=${i(t,"banner.offline")}
        ></pg-banner>`;case"conflict":return o`<pg-banner
          class="conflict"
          variant="danger"
          .text=${i(t,"banner.conflict")}
          .actionLabel=${i(t,"banner.conflict_action")}
          @pg-action=${this._onBannerReload}
        ></pg-banner>`;case"action_error":return o`<pg-banner
          class="action-error"
          variant="danger"
          .text=${this._actionErrorText(t)}
        ></pg-banner>`}}_renderPropStale(e){return o`<pg-banner
      class="prop-stale"
      variant="danger"
      .text=${i(e,"banner.prop_stale")}
      .actionLabel=${i(e,"banner.prop_stale_action")}
      @pg-action=${this._onProposalReload}
    ></pg-banner>`}_renderOccStale(e){return o`<pg-banner
      class="occ-stale"
      variant="danger"
      .text=${i(e,"banner.occ_stale")}
      .actionLabel=${i(e,"banner.occ_stale_action")}
      @pg-action=${this._onOccurrenceReload}
    ></pg-banner>`}_renderDevMergeStale(e){return o`<pg-banner
      class="dev-merge-stale"
      variant="danger"
      .text=${i(e,"banner.mrg_start_stale")}
      .actionLabel=${i(e,"banner.prop_stale_action")}
      @pg-action=${this._onDeviceMergeReload}
    ></pg-banner>`}_renderReviewMergeStale(e){return o`<pg-banner
      class="review-merge-stale"
      variant="danger"
      .text=${i(e,"banner.mrg_start_stale")}
      .actionLabel=${i(e,"banner.conflict_action")}
      @pg-action=${this._onReviewMergeReload}
    ></pg-banner>`}_renderMergeUndoStale(e){return o`<pg-banner
      class="mrg-undo-stale"
      variant="danger"
      .text=${i(e,"banner.mrg_undo_stale")}
      .actionLabel=${i(e,"banner.prop_stale_action")}
      @pg-action=${this._onMergeUndoReload}
    ></pg-banner>`}_renderMergeUndoBlocked(e){return o`<pg-banner
      class="mrg-undo-blocked"
      variant="danger"
      .text=${i(e,"banner.mrg_undo_blocked")}
      .actionLabel=${i(e,"banner.prop_stale_action")}
      @pg-action=${this._onMergeUndoReload}
    ></pg-banner>`}_renderBanners(e){let t=Xn({reloadRequired:this._reloadRequired,offline:this.hass.connected!==!0,conflict:this._detailError==="conflict"||this._devConflict||this._captureConflict,actionError:this._actionError!==null}),n=this._devProposalConflict,s=this._occConflict,l=this._devMergeConflict,d=this._reviewMergeConflict,p=this._undoStale,u=this._undoBlocked;return t.length===0&&!n&&!s&&!l&&!d&&!p&&!u?c:o`<div class="banners">
      ${t.map(m=>this._renderBanner(m,e))}
      ${n?this._renderPropStale(e):c}
      ${s?this._renderOccStale(e):c}
      ${l?this._renderDevMergeStale(e):c}
      ${d?this._renderReviewMergeStale(e):c}
      ${p?this._renderMergeUndoStale(e):c}
      ${u?this._renderMergeUndoBlocked(e):c}
    </div>`}_renderState(e,t){switch(t.kind){case"loading":return this._renderLoading(e);case"error":return this._renderError(e);case"not_loaded":return this._renderNotLoaded(e);case"forbidden":return this._renderForbidden(e);case"empty":return this._renderEmpty(e);default:return this._renderPopulated(e,t)}}render(){if(!this.hass)return c;let e=this._lang,t=Ie({rows:this._rows,loading:this._loading,error:this._error}),n=t.kind==="populated"&&this._wide,s=!this._wide&&(this._comparing||this._selected!==null||this._devSelected!==null),l=this._compareA?.name??i(e,"candidate.unnamed"),d=typeof document<"u"&&getComputedStyle(document.documentElement).direction==="rtl";return o`
      <pg-toolbar
        .hass=${this.hass}
        .narrow=${this.narrow}
        .showBack=${s}
        .refreshLabel=${this._tab==="review"&&!this._comparing?i(e,"nav.refresh"):i(e,"nav.refresh_tab")}
        .backLabel=${this._comparing?i(e,"nav.back_compare",{name:l}):this._tab==="review"?i(e,"nav.back"):i(e,"nav.back_devices")}
        @pg-refresh=${this._onRefresh}
        @pg-back=${this._onBack}
      ></pg-toolbar>
      <pg-tabs
        .lang=${e}
        .ids=${["review","capture","devices"]}
        .active=${this._tab}
        .rtl=${d}
        @pg-tab=${this._onTab}
      ></pg-tabs>
      <main class="body">
        ${this._renderBanners(e)}
        ${this._tab==="review"?o`<div
              class="content ${n?"two-pane":""}"
              role="tabpanel"
              id="panel-review"
              aria-labelledby="tab-review"
            >
              ${this._renderState(e,t)}
            </div>`:this._tab==="capture"?o`<div
                class="content"
                role="tabpanel"
                id="panel-capture"
                aria-labelledby="tab-capture"
                aria-busy=${this._captureLoading?"true":c}
              >
                <pg-capture-tab
                  .lang=${e}
                  .tz=${this.hass.config.time_zone}
                  .wide=${this._wide}
                  .targets=${this._capture?.targets??null}
                  .targetsLoading=${this._captureLoading&&this._capture===null}
                  .targetsError=${this._captureError}
                  .open=${this._capture?.open??null}
                  .latest=${this._capture?.latest??null}
                  .trace=${this._captureTrace}
                  .traceLoading=${this._captureTraceLoading}
                  .state=${this._captureStateValue()}
                  .reasonCode=${this._capture?.open?null:this._capture?.latest?.reason_code??null}
                  .maxOpenMin=${this._capture?.max_open_min??60}
                  .target=${h.capture.target}
                  .name=${h.capture.newName}
                  .targetGone=${this._captureTargetGone}
                  .pending=${this._capturePending}
                  .canStart=${this._captureCanStart()}
                  .errorText=${this._captureActionError}
                  .disabled=${Re({connected:this.hass.connected===!0,pending:this._capturePending!==null})}
                  .rangeS=${h.residual.rangeS}
                  .residual=${h.residual.answer}
                  .residualLoading=${this._residualLoading}
                  .residualError=${this._residualError}
                  .draft=${h.draft}
                  .preview=${h.capture.preview}
                  .previewLoading=${h.capture.previewLoading}
                  .previewError=${h.capture.previewError}
                  .previewErrorCode=${this._previewErrCode}
                  .previewReason=${this._previewReasonText()}
                  .stale=${this._previewStale()}
                  .creating=${h.capture.creating}
                  .createError=${h.capture.createError}
                  .saved=${h.capture.saved}
                  .resnap=${h.capture.resnap}
                  .createReady=${this._createReady()}
                  @pg-target=${this._onCaptureTarget}
                  @pg-start=${this._onCaptureStart}
                  @pg-stop=${this._onCaptureStop}
                  @pg-cancel=${this._onCaptureCancel}
                  @pg-check=${this._onCaptureCheck}
                  @pg-retry=${this._onCaptureCheck}
                  @pg-delete=${this._onCaptureDelete}
                  @pg-reassign=${this._onCaptureReassign}
                  @pg-range=${this._onResidualRange}
                  @pg-page=${this._onResidualPage}
                  @pg-zoom=${this._onResidualZoom}
                  @pg-residual-retry=${this._onResidualRetry}
                  @pg-draft=${this._onDraft}
                  @pg-pan=${this._onDraftPan}
                  @pg-preview=${this._onPreview}
                  @pg-create=${this._onCreate}
                  @pg-open-review=${this._onOpenReview}
                ></pg-capture-tab>
              </div>`:o`<div
                class="content"
                role="tabpanel"
                id="panel-devices"
                aria-labelledby="tab-devices"
              >
                <pg-devices-tab
                .lang=${e}
                .tz=${this.hass.config.time_zone}
                .wide=${this._wide}
                .rows=${h.devices.rows}
                .loading=${h.devices.loading}
                .error=${h.devices.error}
                .selected=${this._devSelected}
                .detail=${this._devDetail}
                .detailLoading=${this._devDetailLoading}
                .detailError=${this._devDetailError}
                .report=${this._report}
                .reportLoading=${this._reportLoading}
                .reportError=${this._reportError}
                .compare=${this._compareView()}
                .checking=${this._devDetailLoading}
                .disabled=${Re({connected:this.hass.connected===!0,pending:this._dialogPending})}
                .proposalPending=${this._devProposalPending}
                .proposalError=${this._devProposalError}
                .offline=${this.hass.connected!==!0}
                .mergeUndo=${this._devDetail?.merge_undo??null}
                .pendingStart=${this._occPendingStart}
                .pendingRestoreId=${this._occPendingRestore}
                @pg-select=${this._onDeviceSelect}
                @pg-retry=${this._onRetryDevices}
                @pg-report-retry=${this._onRetryReport}
                @pg-check=${this._onRetryDeviceDetail}
                @pg-action=${this._onAction}
                @pg-occurrence-dismiss=${this._onOccurrenceDismiss}
                @pg-occurrence-restore=${this._onOccurrenceRestore}
                @pg-proposal-accept=${this._onProposalAccept}
                @pg-proposal-discard=${this._onProposalDiscard}
                @pg-merge-open=${this._onMergeDeviceOpen}
                @pg-merge-undo-open=${this._onMergeUndoOpen}
                @pg-change=${this._onCompareChange}
                @pg-close=${this._onCloseCompare}
                @pg-reread=${this._onCompareReread}
              ></pg-devices-tab>
            </div>`}
      </main>
      <pg-toast></pg-toast>
      <pg-rename-dialog
        .lang=${e}
        .dialogKind=${"rename"}
        .heading=${i(e,"rename.title")}
        .initialName=${this._detail?.candidate.name??""}
        .firstLabel=${this._detail?.candidate.first_label??null}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-rename-dialog>
      <pg-confirm-dialog
        .lang=${e}
        .dialogKind=${"confirm"}
        .heading=${i(e,"confirm.title")}
        .initialName=${this._detail?.candidate.name??""}
        .status=${this._detail?.candidate.status??"validated"}
        .gate=${this._detail?.candidate.gate??null}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-confirm-dialog>
      <pg-merge-dialog
        .lang=${e}
        .dialogKind=${"merge"}
        .heading=${i(e,"merge.title",{name:this._detailName(e)})}
        .rows=${this._mergeRows()}
        .targetId=${this._detail?.candidate.signature_id??""}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-merge-dialog>
      <pg-merge-dialog
        class="merge-device"
        .lang=${e}
        .dialogKind=${"merge"}
        .heading=${i(e,"mrg.dev.title",{name:this._devDetail?.device.name??i(e,"candidate.unnamed")})}
        .targetKind=${"device"}
        .replaceNote=${this._devDetail?.pending_merge!=null}
        .rows=${this._devMergeRows()}
        .targetId=${this._devDetail?.device.uuid??""}
        .pending=${this._devMergePending}
        .errorText=${this._devMergeError}
        @pg-submit=${this._onDevMergeSubmit}
        @pg-cancel=${this._onDevMergeCancel}
      ></pg-merge-dialog>
      <pg-merge-device-dialog
        .lang=${e}
        .dialogKind=${"merge"}
        .heading=${i(e,"mrg.cand.title",{name:this._detailName(e)})}
        .targets=${this._mergeTargets}
        .pending=${this._reviewMergePending}
        .errorText=${this._reviewMergeError}
        @pg-submit=${this._onReviewMergeSubmit}
        @pg-cancel=${this._onReviewMergeCancel}
      ></pg-merge-device-dialog>
      <pg-merge-undo-dialog
        .lang=${e}
        .dialogKind=${"mrgundo"}
        .heading=${i(e,"mrg.undo.title",{name:this._devDetail?.device.name??i(e,"candidate.unnamed")})}
        .pending=${this._undoPending}
        .errorText=${this._undoError}
        @pg-submit=${this._onMergeUndoSubmit}
        @pg-cancel=${this._onMergeUndoCancel}
      ></pg-merge-undo-dialog>
      <pg-dismiss-dialog
        .lang=${e}
        .dialogKind=${"dismiss"}
        .heading=${i(e,"dismiss.title",{name:this._detailName(e)})}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-dismiss-dialog>
      <pg-occurrence-dismiss-dialog
        .lang=${e}
        .dialogKind=${"dismiss"}
        .heading=${i(e,"occcfm.title",{when:this._whenText(this._occDialogDetail?.when_ms??null)})}
        .pending=${this._occDialogPending}
        .errorText=${this._occDialogError}
        @pg-submit=${this._onOccDialogSubmit}
        @pg-cancel=${this._onOccDialogCancel}
      ></pg-occurrence-dismiss-dialog>
      <pg-compare-dialog
        .lang=${e}
        .heading=${i(e,"compare.title",{name:this._compareOpener?.name??i(e,"candidate.unnamed")})}
        .candidates=${this._candidatePicks()}
        .devices=${this._devicePicks()}
        .opener=${this._compareOpener?{kind:this._compareOpener.kind,id:this._compareOpener.id}:null}
        .pending=${!1}
        .errorText=${h.devices.error?i(e,"error.generic",{code:h.devices.error}):null}
        @pg-submit=${this._onCompareSubmit}
        @pg-cancel=${this._onCompareCancel}
      ></pg-compare-dialog>
      <pg-capture-delete-dialog
        .lang=${e}
        .dialogKind=${"capdel"}
        .heading=${i(e,"capdel.title")}
        .pending=${this._captureDialogPending}
        .errorText=${this._captureDialogError}
        @pg-submit=${this._onCaptureDialogSubmit}
        @pg-cancel=${this._onCaptureDialogCancel}
      ></pg-capture-delete-dialog>
      <pg-capture-reassign-dialog
        .lang=${e}
        .dialogKind=${"capre"}
        .heading=${i(e,"capre.title")}
        .targets=${this._capture?.targets??null}
        .initialTarget=${h.capture.target}
        .initialName=${h.capture.newName}
        .pending=${this._captureDialogPending}
        .errorText=${this._captureDialogError}
        @pg-submit=${this._onCaptureDialogSubmit}
        @pg-cancel=${this._onCaptureDialogCancel}
      ></pg-capture-reassign-dialog>
    `}};customElements.get("powerguesser-panel")||customElements.define("powerguesser-panel",Lr);export{Lr as PowerguesserPanel};
/*! Bundled license information:

@lit/reactive-element/css-tag.js:
  (**
   * @license
   * Copyright 2019 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

@lit/reactive-element/reactive-element.js:
lit-html/lit-html.js:
lit-element/lit-element.js:
  (**
   * @license
   * Copyright 2017 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)

lit-html/is-server.js:
  (**
   * @license
   * Copyright 2022 Google LLC
   * SPDX-License-Identifier: BSD-3-Clause
   *)
*/
