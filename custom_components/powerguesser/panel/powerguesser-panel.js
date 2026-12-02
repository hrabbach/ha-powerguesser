var Me=globalThis,ze=Me.ShadowRoot&&(Me.ShadyCSS===void 0||Me.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,Je=Symbol(),mr=new WeakMap,he=class{constructor(r,e,t){if(this._$cssResult$=!0,t!==Je)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=r,this.t=e}get styleSheet(){let r=this.o,e=this.t;if(ze&&r===void 0){let t=e!==void 0&&e.length===1;t&&(r=mr.get(e)),r===void 0&&((this.o=r=new CSSStyleSheet).replaceSync(this.cssText),t&&mr.set(e,r))}return r}toString(){return this.cssText}},fr=i=>new he(typeof i=="string"?i:i+"",void 0,Je),g=(i,...r)=>{let e=i.length===1?i[0]:r.reduce((t,n,s)=>t+(l=>{if(l._$cssResult$===!0)return l.cssText;if(typeof l=="number")return l;throw Error("Value passed to 'css' function must be a 'css' function result: "+l+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(n)+i[s+1],i[0]);return new he(e,i,Je)},vr=(i,r)=>{if(ze)i.adoptedStyleSheets=r.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let e of r){let t=document.createElement("style"),n=Me.litNonce;n!==void 0&&t.setAttribute("nonce",n),t.textContent=e.cssText,i.appendChild(t)}},Qe=ze?i=>i:i=>i instanceof CSSStyleSheet?(r=>{let e="";for(let t of r.cssRules)e+=t.cssText;return fr(e)})(i):i;var{is:bi,defineProperty:_i,getOwnPropertyDescriptor:wi,getOwnPropertyNames:yi,getOwnPropertySymbols:xi,getPrototypeOf:$i}=Object,qe=globalThis,br=qe.trustedTypes,ki=br?br.emptyScript:"",Si=qe.reactiveElementPolyfillSupport,ge=(i,r)=>i,et={toAttribute(i,r){switch(r){case Boolean:i=i?ki:null;break;case Object:case Array:i=i==null?i:JSON.stringify(i)}return i},fromAttribute(i,r){let e=i;switch(r){case Boolean:e=i!==null;break;case Number:e=i===null?null:Number(i);break;case Object:case Array:try{e=JSON.parse(i)}catch{e=null}}return e}},wr=(i,r)=>!bi(i,r),_r={attribute:!0,type:String,converter:et,reflect:!1,useDefault:!1,hasChanged:wr};Symbol.metadata??=Symbol("metadata"),qe.litPropertyMetadata??=new WeakMap;var U=class extends HTMLElement{static addInitializer(r){this._$Ei(),(this.l??=[]).push(r)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(r,e=_r){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(r)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(r,e),!e.noAccessor){let t=Symbol(),n=this.getPropertyDescriptor(r,t,e);n!==void 0&&_i(this.prototype,r,n)}}static getPropertyDescriptor(r,e,t){let{get:n,set:s}=wi(this.prototype,r)??{get(){return this[e]},set(l){this[e]=l}};return{get:n,set(l){let d=n?.call(this);s?.call(this,l),this.requestUpdate(r,d,t)},configurable:!0,enumerable:!0}}static getPropertyOptions(r){return this.elementProperties.get(r)??_r}static _$Ei(){if(this.hasOwnProperty(ge("elementProperties")))return;let r=$i(this);r.finalize(),r.l!==void 0&&(this.l=[...r.l]),this.elementProperties=new Map(r.elementProperties)}static finalize(){if(this.hasOwnProperty(ge("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(ge("properties"))){let e=this.properties,t=[...yi(e),...xi(e)];for(let n of t)this.createProperty(n,e[n])}let r=this[Symbol.metadata];if(r!==null){let e=litPropertyMetadata.get(r);if(e!==void 0)for(let[t,n]of e)this.elementProperties.set(t,n)}this._$Eh=new Map;for(let[e,t]of this.elementProperties){let n=this._$Eu(e,t);n!==void 0&&this._$Eh.set(n,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(r){let e=[];if(Array.isArray(r)){let t=new Set(r.flat(1/0).reverse());for(let n of t)e.unshift(Qe(n))}else r!==void 0&&e.push(Qe(r));return e}static _$Eu(r,e){let t=e.attribute;return t===!1?void 0:typeof t=="string"?t:typeof r=="string"?r.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(r=>this.enableUpdating=r),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(r=>r(this))}addController(r){(this._$EO??=new Set).add(r),this.renderRoot!==void 0&&this.isConnected&&r.hostConnected?.()}removeController(r){this._$EO?.delete(r)}_$E_(){let r=new Map,e=this.constructor.elementProperties;for(let t of e.keys())this.hasOwnProperty(t)&&(r.set(t,this[t]),delete this[t]);r.size>0&&(this._$Ep=r)}createRenderRoot(){let r=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return vr(r,this.constructor.elementStyles),r}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(r=>r.hostConnected?.())}enableUpdating(r){}disconnectedCallback(){this._$EO?.forEach(r=>r.hostDisconnected?.())}attributeChangedCallback(r,e,t){this._$AK(r,t)}_$ET(r,e){let t=this.constructor.elementProperties.get(r),n=this.constructor._$Eu(r,t);if(n!==void 0&&t.reflect===!0){let s=(t.converter?.toAttribute!==void 0?t.converter:et).toAttribute(e,t.type);this._$Em=r,s==null?this.removeAttribute(n):this.setAttribute(n,s),this._$Em=null}}_$AK(r,e){let t=this.constructor,n=t._$Eh.get(r);if(n!==void 0&&this._$Em!==n){let s=t.getPropertyOptions(n),l=typeof s.converter=="function"?{fromAttribute:s.converter}:s.converter?.fromAttribute!==void 0?s.converter:et;this._$Em=n;let d=l.fromAttribute(e,s.type);this[n]=d??this._$Ej?.get(n)??d,this._$Em=null}}requestUpdate(r,e,t,n=!1,s){if(r!==void 0){let l=this.constructor;if(n===!1&&(s=this[r]),t??=l.getPropertyOptions(r),!((t.hasChanged??wr)(s,e)||t.useDefault&&t.reflect&&s===this._$Ej?.get(r)&&!this.hasAttribute(l._$Eu(r,t))))return;this.C(r,e,t)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(r,e,{useDefault:t,reflect:n,wrapped:s},l){t&&!(this._$Ej??=new Map).has(r)&&(this._$Ej.set(r,l??e??this[r]),s!==!0||l!==void 0)||(this._$AL.has(r)||(this.hasUpdated||t||(e=void 0),this._$AL.set(r,e)),n===!0&&this._$Em!==r&&(this._$Eq??=new Set).add(r))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let r=this.scheduleUpdate();return r!=null&&await r,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[n,s]of this._$Ep)this[n]=s;this._$Ep=void 0}let t=this.constructor.elementProperties;if(t.size>0)for(let[n,s]of t){let{wrapped:l}=s,d=this[n];l!==!0||this._$AL.has(n)||d===void 0||this.C(n,void 0,s,d)}}let r=!1,e=this._$AL;try{r=this.shouldUpdate(e),r?(this.willUpdate(e),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(e)):this._$EM()}catch(t){throw r=!1,this._$EM(),t}r&&this._$AE(e)}willUpdate(r){}_$AE(r){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(r)),this.updated(r)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(r){return!0}update(r){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(r){}firstUpdated(r){}};U.elementStyles=[],U.shadowRootOptions={mode:"open"},U[ge("elementProperties")]=new Map,U[ge("finalized")]=new Map,Si?.({ReactiveElement:U}),(qe.reactiveElementVersions??=[]).push("2.1.2");var ot=globalThis,yr=i=>i,Ne=ot.trustedTypes,xr=Ne?Ne.createPolicy("lit-html",{createHTML:i=>i}):void 0,Lr="$lit$",F=`lit$${Math.random().toFixed(9).slice(2)}$`,Rr="?"+F,Ei=`<${Rr}>`,Q=document,fe=()=>Q.createComment(""),ve=i=>i===null||typeof i!="object"&&typeof i!="function",lt=Array.isArray,Ci=i=>lt(i)||typeof i?.[Symbol.iterator]=="function",tt=`[ 	
\f\r]`,me=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,$r=/-->/g,kr=/>/g,Y=RegExp(`>|${tt}(?:([^\\s"'>=/]+)(${tt}*=${tt}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),Sr=/'/g,Er=/"/g,Tr=/^(?:script|style|textarea|title)$/i,dt=i=>(r,...e)=>({_$litType$:i,strings:r,values:e}),o=dt(1),w=dt(2),la=dt(3),ee=Symbol.for("lit-noChange"),c=Symbol.for("lit-nothing"),Cr=new WeakMap,J=Q.createTreeWalker(Q,129);function Dr(i,r){if(!lt(i)||!i.hasOwnProperty("raw"))throw Error("invalid template strings array");return xr!==void 0?xr.createHTML(r):r}var Li=(i,r)=>{let e=i.length-1,t=[],n,s=r===2?"<svg>":r===3?"<math>":"",l=me;for(let d=0;d<e;d++){let p=i[d],u,m,v=-1,y=0;for(;y<p.length&&(l.lastIndex=y,m=l.exec(p),m!==null);)y=l.lastIndex,l===me?m[1]==="!--"?l=$r:m[1]!==void 0?l=kr:m[2]!==void 0?(Tr.test(m[2])&&(n=RegExp("</"+m[2],"g")),l=Y):m[3]!==void 0&&(l=Y):l===Y?m[0]===">"?(l=n??me,v=-1):m[1]===void 0?v=-2:(v=l.lastIndex-m[2].length,u=m[1],l=m[3]===void 0?Y:m[3]==='"'?Er:Sr):l===Er||l===Sr?l=Y:l===$r||l===kr?l=me:(l=Y,n=void 0);let x=l===Y&&i[d+1].startsWith("/>")?" ":"";s+=l===me?p+Ei:v>=0?(t.push(u),p.slice(0,v)+Lr+p.slice(v)+F+x):p+F+(v===-2?d:x)}return[Dr(i,s+(i[e]||"<?>")+(r===2?"</svg>":r===3?"</math>":"")),t]},be=class i{constructor({strings:r,_$litType$:e},t){let n;this.parts=[];let s=0,l=0,d=r.length-1,p=this.parts,[u,m]=Li(r,e);if(this.el=i.createElement(u,t),J.currentNode=this.el.content,e===2||e===3){let v=this.el.content.firstChild;v.replaceWith(...v.childNodes)}for(;(n=J.nextNode())!==null&&p.length<d;){if(n.nodeType===1){if(n.hasAttributes())for(let v of n.getAttributeNames())if(v.endsWith(Lr)){let y=m[l++],x=n.getAttribute(v).split(F),S=/([.?@])?(.*)/.exec(y);p.push({type:1,index:s,name:S[2],strings:x,ctor:S[1]==="."?nt:S[1]==="?"?it:S[1]==="@"?at:le}),n.removeAttribute(v)}else v.startsWith(F)&&(p.push({type:6,index:s}),n.removeAttribute(v));if(Tr.test(n.tagName)){let v=n.textContent.split(F),y=v.length-1;if(y>0){n.textContent=Ne?Ne.emptyScript:"";for(let x=0;x<y;x++)n.append(v[x],fe()),J.nextNode(),p.push({type:2,index:++s});n.append(v[y],fe())}}}else if(n.nodeType===8)if(n.data===Rr)p.push({type:2,index:s});else{let v=-1;for(;(v=n.data.indexOf(F,v+1))!==-1;)p.push({type:7,index:s}),v+=F.length-1}s++}}static createElement(r,e){let t=Q.createElement("template");return t.innerHTML=r,t}};function oe(i,r,e=i,t){if(r===ee)return r;let n=t!==void 0?e._$Co?.[t]:e._$Cl,s=ve(r)?void 0:r._$litDirective$;return n?.constructor!==s&&(n?._$AO?.(!1),s===void 0?n=void 0:(n=new s(i),n._$AT(i,e,t)),t!==void 0?(e._$Co??=[])[t]=n:e._$Cl=n),n!==void 0&&(r=oe(i,n._$AS(i,r.values),n,t)),r}var rt=class{constructor(r,e){this._$AV=[],this._$AN=void 0,this._$AD=r,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(r){let{el:{content:e},parts:t}=this._$AD,n=(r?.creationScope??Q).importNode(e,!0);J.currentNode=n;let s=J.nextNode(),l=0,d=0,p=t[0];for(;p!==void 0;){if(l===p.index){let u;p.type===2?u=new _e(s,s.nextSibling,this,r):p.type===1?u=new p.ctor(s,p.name,p.strings,this,r):p.type===6&&(u=new st(s,this,r)),this._$AV.push(u),p=t[++d]}l!==p?.index&&(s=J.nextNode(),l++)}return J.currentNode=Q,n}p(r){let e=0;for(let t of this._$AV)t!==void 0&&(t.strings!==void 0?(t._$AI(r,t,e),e+=t.strings.length-2):t._$AI(r[e])),e++}},_e=class i{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(r,e,t,n){this.type=2,this._$AH=c,this._$AN=void 0,this._$AA=r,this._$AB=e,this._$AM=t,this.options=n,this._$Cv=n?.isConnected??!0}get parentNode(){let r=this._$AA.parentNode,e=this._$AM;return e!==void 0&&r?.nodeType===11&&(r=e.parentNode),r}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(r,e=this){r=oe(this,r,e),ve(r)?r===c||r==null||r===""?(this._$AH!==c&&this._$AR(),this._$AH=c):r!==this._$AH&&r!==ee&&this._(r):r._$litType$!==void 0?this.$(r):r.nodeType!==void 0?this.T(r):Ci(r)?this.k(r):this._(r)}O(r){return this._$AA.parentNode.insertBefore(r,this._$AB)}T(r){this._$AH!==r&&(this._$AR(),this._$AH=this.O(r))}_(r){this._$AH!==c&&ve(this._$AH)?this._$AA.nextSibling.data=r:this.T(Q.createTextNode(r)),this._$AH=r}$(r){let{values:e,_$litType$:t}=r,n=typeof t=="number"?this._$AC(r):(t.el===void 0&&(t.el=be.createElement(Dr(t.h,t.h[0]),this.options)),t);if(this._$AH?._$AD===n)this._$AH.p(e);else{let s=new rt(n,this),l=s.u(this.options);s.p(e),this.T(l),this._$AH=s}}_$AC(r){let e=Cr.get(r.strings);return e===void 0&&Cr.set(r.strings,e=new be(r)),e}k(r){lt(this._$AH)||(this._$AH=[],this._$AR());let e=this._$AH,t,n=0;for(let s of r)n===e.length?e.push(t=new i(this.O(fe()),this.O(fe()),this,this.options)):t=e[n],t._$AI(s),n++;n<e.length&&(this._$AR(t&&t._$AB.nextSibling,n),e.length=n)}_$AR(r=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);r!==this._$AB;){let t=yr(r).nextSibling;yr(r).remove(),r=t}}setConnected(r){this._$AM===void 0&&(this._$Cv=r,this._$AP?.(r))}},le=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(r,e,t,n,s){this.type=1,this._$AH=c,this._$AN=void 0,this.element=r,this.name=e,this._$AM=n,this.options=s,t.length>2||t[0]!==""||t[1]!==""?(this._$AH=Array(t.length-1).fill(new String),this.strings=t):this._$AH=c}_$AI(r,e=this,t,n){let s=this.strings,l=!1;if(s===void 0)r=oe(this,r,e,0),l=!ve(r)||r!==this._$AH&&r!==ee,l&&(this._$AH=r);else{let d=r,p,u;for(r=s[0],p=0;p<s.length-1;p++)u=oe(this,d[t+p],e,p),u===ee&&(u=this._$AH[p]),l||=!ve(u)||u!==this._$AH[p],u===c?r=c:r!==c&&(r+=(u??"")+s[p+1]),this._$AH[p]=u}l&&!n&&this.j(r)}j(r){r===c?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,r??"")}},nt=class extends le{constructor(){super(...arguments),this.type=3}j(r){this.element[this.name]=r===c?void 0:r}},it=class extends le{constructor(){super(...arguments),this.type=4}j(r){this.element.toggleAttribute(this.name,!!r&&r!==c)}},at=class extends le{constructor(r,e,t,n,s){super(r,e,t,n,s),this.type=5}_$AI(r,e=this){if((r=oe(this,r,e,0)??c)===ee)return;let t=this._$AH,n=r===c&&t!==c||r.capture!==t.capture||r.once!==t.once||r.passive!==t.passive,s=r!==c&&(t===c||n);n&&this.element.removeEventListener(this.name,this,t),s&&this.element.addEventListener(this.name,this,r),this._$AH=r}handleEvent(r){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,r):this._$AH.handleEvent(r)}},st=class{constructor(r,e,t){this.element=r,this.type=6,this._$AN=void 0,this._$AM=e,this.options=t}get _$AU(){return this._$AM._$AU}_$AI(r){oe(this,r)}};var Ri=ot.litHtmlPolyfillSupport;Ri?.(be,_e),(ot.litHtmlVersions??=[]).push("3.3.3");var Pr=(i,r,e)=>{let t=e?.renderBefore??r,n=t._$litPart$;if(n===void 0){let s=e?.renderBefore??null;t._$litPart$=n=new _e(r.insertBefore(fe(),s),s,void 0,e??{})}return n._$AI(i),n};var ct=globalThis,f=class extends U{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let r=super.createRenderRoot();return this.renderOptions.renderBefore??=r.firstChild,r}update(r){let e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(r),this._$Do=Pr(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return ee}};f._$litElement$=!0,f.finalized=!0,ct.litElementHydrateSupport?.({LitElement:f});var Ti=ct.litElementPolyfillSupport;Ti?.({LitElement:f});(ct.litElementVersions??=[]).push("4.2.2");var b=g`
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
`;var He={"app.title":"PowerGuesser","nav.menu":"Open sidebar","nav.back":"Back to candidates","nav.refresh":"Refresh candidates","common.na":"n/a","common.loading":"Loading","list.heading_count":"Candidates ({n})","list.note":"Ranked by the share of unexplained energy they explain. The figures are local consistency checks, not measured accuracy.","list.truncated":"Showing {shown} of {total} candidates.","candidate.unnamed":"Unnamed candidate","row.share":"{pct} % of residual energy","row.examples.one":"1 captured example","row.examples.other":"{n} captured examples","row.runs.one":"1 run","row.runs.other":"{n} runs","chip.preview":"Preview","chip.capture":"From captures","chip.overlaps":"Overlaps {device}","chip.overlaps_unknown":"Overlaps a confirmed device","chip.similar_dismissed":"Similar to a dismissed candidate","chip.merged":"{n} merged","chip.plug_session":"Plug session active","detail.empty":"Select a candidate to see its evidence.","detail.share_validated":"Explains {train} % of residual energy (training {train} %, validation {val} %)","detail.share_preview":"Explains {train} % of residual energy","detail.examples.one":"Based on 1 captured example","detail.examples.other":"Based on {n} captured examples","detail.preview_note":"Preview, not yet validated: based on less than 21 days of data. Its estimates are provisional.","action.confirm":"Confirm as device","action.rename":"Rename candidate","action.merge":"Merge candidates…","action.dismiss":"Dismiss candidate","evidence.heading":"Evidence","evidence.caveat":"Heuristics, not accuracy","evidence.pending":"Evidence is being computed in the background. Check again in a few minutes.","evidence.pending_action":"Check again","evidence.failed":"Evidence unavailable, will retry at the next learning run.","ov.runs":"Runs","ov.captured":"Captured","ov.first":"First run","ov.last":"Last run","ov.observed":"Days observed","ov.observed_value":"{observed} of {days}","ov.tz":"Time zone","runs.heading":"Recent runs, newest first","runs.none":"No runs yet","runs.col.when":"When","runs.col.duration":"Duration","runs.col.step":"Step","runs.col.energy":"Energy","runs.col.source":"Source","runs.source.detected":"Detected","runs.source.captured":"Captured","runs.source.captured_unmatched":"Captured, not matched by the detector","runs.more":"…and {n} more","runs.show_all":"Show all {n}","runs.show_less":"Show fewer","rhythm.heading":"Rhythm","rhythm.too_few":"Too few runs yet ({n} of {min} needed)","rhythm.freq":"Frequency","rhythm.freq_value":"about {perDay} per day ({perWeek} per week)","rhythm.tod":"Time of day","rhythm.tod_range":"mostly {from}–{to}","rhythm.tod_none":"no fixed time of day","rhythm.weekdays":"Weekdays","rhythm.weekdays_top":"most often {days}","rhythm.weekdays_flat":"spread over the week","rhythm.gap":"Typical gap","rhythm.basis":"From {n} runs over {d} observed days","profile.heading":"Profile","profile.step":"Typical step","profile.duration":"Typical duration","profile.per_run":"Energy per run","profile.per_day":"Energy per day","profile.phase":"Phase","hints.heading":"Hints (heuristic)","hints.none":"None triggered","hint.few_runs":"Few runs ({n})","hint.wide_step_spread":"Step size varies widely","hint.short_coverage":"Short coverage ({d} observed days)","hint.unknown":"Other hint ({code})","confirm.title":"Confirm device","confirm.body":"Confirming creates a device with power and energy sensors that PowerGuesser estimates locally.","confirm.field":"Device name","confirm.warn_preview":"Unvalidated: this candidate is based on less than 21 days of data. Its estimates are provisional.","confirm.warn_gate":"Preview from captures: based on {runs}; confirming needs at least {required}, or tick Confirm anyway.","runs_captured.one":"1 captured run","runs_captured.other":"{n} captured runs","confirm.anyway":"Confirm anyway","confirm.cta":"Confirm device","confirm.cancel":"Cancel confirmation","confirm.pending":"Confirming…","rename.title":"Rename candidate","rename.field":"Name","rename.first_seen":"First seen as: {label}","rename.cta":"Save name","rename.cancel":"Cancel rename","rename.pending":"Saving name…","name.invalid":"Enter a name of 1 to 64 characters without control characters.","merge.title":"Merge into {name}","merge.body":"The selected candidates are combined into this one. They will no longer be listed, and later learning runs map them to this candidate. The shares and scores shown update at the next learning run.","merge.field":"Candidates to merge into this one","merge.none_selected":"Select at least one candidate.","merge.cta":"Merge candidates","merge.cancel":"Cancel merge","merge.pending":"Merging…","dismiss.title":"Dismiss {name}?","dismiss.body":"It disappears from this list and cannot be restored from here.","dismiss.cta":"Dismiss candidate","dismiss.cancel":"Keep candidate","dismiss.pending":"Dismissing…","toast.confirmed":"“{name}” confirmed as a device.","toast.renamed":"Renamed to “{name}”.","toast.merged":"Candidates merged into “{name}”.","toast.dismissed":"“{name}” dismissed.","banner.reload_required":"PowerGuesser was updated. Reload this page to use the new version.","banner.reload_action":"Reload page","banner.offline":"Connection to Home Assistant lost. Actions are unavailable until it returns.","banner.conflict":"This candidate changed or is no longer available because a learning run replaced it. Reload the list, then try again.","banner.conflict_action":"Reload list","error.generic":"The action failed. Try again. ({code})","error.not_loaded":"PowerGuesser is not running. Reload the integration, then try again.","error.load_heading":"Could not load candidates","error.load_body":"Check that PowerGuesser is loaded and the connection to Home Assistant is up, then try again.","error.retry":"Try again","empty.heading":"No candidates to review yet","empty.body":"Run learning first. Candidates appear here once a learning run has found repeating loads.","orphans.one":"1 captured run has no target. Reassign or delete it with the PowerGuesser capture actions.","orphans.other":"{n} captured runs have no target. Reassign or delete them with the PowerGuesser capture actions.","forbidden.heading":"Administrator access required","forbidden.body":"Only administrators can review PowerGuesser candidates.","chart.unit":"W","chart.gap_legend":"No data","traces.heading":"Power traces","traces.intro":"Raw power around each run, starting at the switch-on step, so you can judge whether runs look alike.","traces.load":"Load power traces","traces.hide":"Hide power traces","traces.need_evidence":"Available once the evidence is ready.","traces.view_multiples":"Small multiples","traces.view_overlay":"Overlay","traces.shown":"Showing {shown} of {total} stored runs, newest first.","traces.all.one":"The only stored run is shown.","traces.all.other":"All {n} stored runs are shown.","traces.more.one":"Load 1 more","traces.more.other":"Load {n} more","traces.loading_more":"Loading…","traces.scale":"Same scale in every panel: 0 to {x} since switch-on, 0 to {y} W.","traces.axis_x":"Time since switch-on","traces.none":"No runs to show yet. New runs appear here when PowerGuesser detects this pattern again.","traces.aged_tile":"Power data aged out of the buffer","traces.aged_all":"None of these runs has power data left in the 90-day buffer.","traces.gaps":"Gap in data","traces.error":"Could not load the power traces.","traces.tile_label":"Run {when}: {duration}, {step}, peak {peak}","traces.overlay_label":"{n} runs overlaid, peak up to {peak}","heat.heading":"Weekday and hour","heat.caption.one":"1 detected run, by weekday and start hour ({tz}). Captured runs the detector missed are not counted.","heat.caption.other":"{n} detected runs, by weekday and start hour ({tz}). Captured runs the detector missed are not counted.","heat.table_label":"Detected runs by weekday and start hour","heat.corner":"Weekday and hour","heat.cell.one":"{day} {from}–{to}: 1 run","heat.cell.other":"{day} {from}–{to}: {n} runs","heat.legend":"Runs in that hour","heat.none":"No detected runs yet, so there is nothing to plot. The heatmap fills in as PowerGuesser detects runs.","heat.unavailable":"The heatmap is unavailable until the evidence has been recomputed.","tab.label":"Sections","tab.review":"Review","tab.capture":"Capture","tab.devices":"Devices","nav.refresh_tab":"Refresh this view","nav.back_devices":"Back to devices","nav.back_compare":"Back to {name}","group.candidates":"Candidates","group.devices":"Devices","kind.switched":"Switched","kind.program":"Program","compare.kind_candidate":"Candidate","compare.kind_device":"Device","action.compare":"Compare with…","compare.title":"Compare {name} with…","compare.body":"Pick a candidate or a confirmed device.","compare.cta":"Show comparison","compare.cancel":"Cancel comparison","compare.none_selected":"Select one item to compare.","compare.empty":"Nothing else to compare with yet. Capture a new device on the Capture tab, or wait until PowerGuesser finds more candidates.","compare.heading":"Comparison","compare.change":"Change comparison…","compare.close":"Close comparison","compare.trace_heading":"Median power trace","compare.legend.one":"{side}: {name}, 1 run","compare.legend.other":"{side}: {name}, median of {n} runs","compare.band_note":"Band: 10th to 90th percentile of the runs (flat tint for A, hatched for B).","compare.no_band":"Too few runs for a band.","compare.no_trace":"No trace available.","compare.aligned":"Aligned at the switch-on step.","compare.chart_label":"Median traces of {a} and {b}, aligned at the switch-on step","compare.diff_heading":"Differences","compare.diff_note":"Difference is B minus A.","compare.col_metric":"Measure","compare.col_diff":"Difference","compare.runs_per_day":"Runs per day","compare.pattern_heading":"Pattern","compare.not_comparable":"not comparable","compare.step_note":"A switched device's step is its switch-on step, a program's is its plateau, so the two cannot be compared.","compare.state_none":"{name} has no evidence yet.","compare.state_pending":"Evidence for {name} is still being computed.","compare.state_failed":"Evidence for {name} is unavailable.","compare.error":"Could not load the comparison.","cap.heading":"Capture","cap.target.heading":"Capture target","cap.target.field":"Capture for","cap.target.choose":"Choose a target","cap.target.new":"New device…","cap.target.hint":"Choose the target before you preview or start, so it is not reported as its own twin.","cap.live.heading":"Live capture","cap.live.idle":"Switch the device on, press Start capture, and press Stop capture once it has switched off.","cap.start":"Start capture","cap.start_pending":"Starting…","cap.stop":"Stop capture","cap.stop_pending":"Stopping…","cap.cancel":"Cancel capture","cap.live.recording":"Recording since {time}. Press Stop capture after the device has switched off. It stops by itself after {min} min.","cap.live.target_for":"Capturing for {name}.","cap.live.settling":"Stopped. Settling the result takes 1 to 3 minutes.","cap.live.state.recording":"Recording","cap.live.state.resolving":"Settling","cap.live.state.done":"Settled","cap.live.state.failed":"Failed","cap.live.state.cancelled":"Cancelled","cap.live.state.interrupted":"Interrupted","cap.live.failed.no_off_edge":"No switch-off was found. The device may still have been running when the capture ended.","cap.live.failed.no_edge_pair":"No switch-on and switch-off pair was found.","cap.live.failed.timeout":"The capture ran out of time and stopped by itself.","cap.live.failed.restart":"Home Assistant restarted during the capture.","cap.live.failed.metered_or_flat":"The run is already covered by a metered device, so it leaves no step in the unexplained power.","cap.live.failed.generic":"The capture did not finish ({code}).","cap.live.busy_elsewhere":"A capture is already open. Stop or cancel it before starting another.","cap.live.none":"No capture yet. Start a live capture and its settled result appears here.","cap.err.invalid_window":"The end must be after the start.","cap.err.future_end":"The end is in the future.","cap.err.window_too_long":"The window is longer than {max_hours} hours.","cap.err.too_short_for_rate":"The window is shorter than {min_seconds} seconds, too short for this meter.","cap.err.interval_too_coarse":"This meter's sample interval is too coarse to detect steps.","cap.err.outside_buffer":"The window is outside the stored power data.","cap.err.across_gap":"The window contains missing power data.","cap.err.ambiguous_local_time":"That local time occurs twice because of a clock change. Choose a time outside the repeated hour.","cap.err.nonexistent_local_time":"That local time does not exist because of a clock change.","cap.err.name":"Enter a device name for the new device.","cap.err.target":"The target no longer exists. Choose another.","cap.err.store_full":"The capture store is full of teaching captures. Delete one first.","chart.empty":"No power data in this range. Choose another range, or move with Earlier and Later.","chart.residual_name":"Unexplained power","chart.residual_summary":"Unexplained power, {from} to {to}: {min} to {max} W.","chart.residual_gaps.one":"1 gap in the data.","chart.residual_gaps.other":"{n} gaps in the data.","chart.error":"Could not load the power data.","chart.loaded_at":"Loaded at {time}","chart.stale_buffer":"The newest sample is from {when}. PowerGuesser may not be receiving power data right now.","win.heading":"Select a past window","win.intro":"Mark the time the device ran. PowerGuesser snaps it to the real switch-on and switch-off steps.","win.range_label":"Time range","win.earlier":"Earlier","win.later":"Later","win.buffer_start":"The stored power data starts {when}.","win.loading_range":"Loading {range}…","win.arm":"Select window","win.disarm":"Stop selecting","win.armed_hint":"Drag across the chart to mark the window.","win.zoom_hint":"Select a point on the chart to zoom to 6 hours, then mark the window.","win.start":"Window start","win.end":"Window end","win.tz":"Times are in {tz}.","win.span":"Selected: {duration}","win.status_none":"No window selected.","win.status_set":"Window selected: {from} to {to}, {duration}. Adjust the handles or times, then preview.","win.too_short_drag":"That selection was too short. Drag a longer span.","win.handle_start":"Window start handle","win.handle_end":"Window end handle","win.clear":"Clear selection","win.preview":"Preview snapped window","win.preview_pending":"Previewing…","win.stale":"The window changed since the preview. Preview again before creating.","win.legend_draft":"Selected window","result.heading_preview":"Preview of the snapped window","result.heading_settled":"Latest capture","result.nothing_saved":"Nothing is saved until you create the capture.","result.stale_chip":"Out of date","result.resnap_chip":"Snap changed","result.resnap":"The snapped window changed while you were reviewing it. Check the new result, then create again.","result.verdict.clean":"Clean","result.verdict.contaminated":"Contaminated","result.verdict.ambiguous":"Ambiguous","result.verdict.none":"No pair found","result.verdict_text.clean":"One clear switch-on and switch-off pair. It can teach PowerGuesser.","result.verdict_text.contaminated":"It will not be used for teaching because of the points below.","result.verdict_text.ambiguous":"Two pairs fit about equally well, so it will not be used for teaching. Draw a narrower window around the run you mean.","result.flag.inside_edges":"Other steps happen inside the run.","result.flag.magnitude_mismatch":"The switch-on and switch-off sizes differ.","result.flag.timing_pm_1_sample":"The timing is uncertain by about one sample.","result.on":"Switched on","result.off":"Switched off","result.window_echo":"Chosen window: {from} to {to}","result.similar_heading":"Most similar","result.similar_none":"Nothing similar found.","result.twin":"Near twin","result.twin_text":"This looks the same as {name}. You can still create it.","result.earlier.one":"1 earlier run in the last {days} days looks like this.","result.earlier.other":"{n} earlier runs in the last {days} days look like this.","result.earlier_unavailable":"Earlier runs could not be counted.","result.teaching_yes":"Used for teaching.","result.teaching_no":"Not used for teaching.","result.target_gone":"The target of this capture no longer exists. Reassign it or delete it.","result.create":"Create capture","result.create_pending":"Creating…","result.create_none_hint":"Nothing to save: no pair was found.","result.created":"Saved. It now appears in Review as “{name}”.","result.open_review":"Open Review","result.delete":"Delete capture","result.reassign":"Reassign capture…","capdel.title":"Delete this capture?","capdel.body":"It is removed from PowerGuesser and no longer teaches it. Your power data is not changed.","capdel.cta":"Delete capture","capdel.cancel":"Keep capture","capdel.pending":"Deleting…","capre.title":"Reassign capture","capre.body":"Choose the target this capture should teach.","capre.cta":"Reassign capture","capre.cancel":"Keep assignment","capre.pending":"Reassigning…","toast.capture_created":"Capture saved for “{name}”.","toast.capture_deleted":"Capture deleted.","toast.capture_reassigned":"Capture reassigned to “{name}”.","dev.heading_count":"Devices ({n})","dev.note":"Confirmed devices with their validation and drift status. Read-only.","dev.empty.heading":"No confirmed devices yet","dev.empty.body":"Confirm a candidate in Review and it appears here.","dev.error_heading":"Could not load devices","dev.detail_empty":"Select a device to see its details.","dev.chip.unvalidated":"Unvalidated","dev.chip.validated_session":"Validated (plug session)","dev.chip.validated_class":"Validated (peer plugs)","dev.chip.drift":"Drift detected","dev.row.error":"Energy error {pct} %","dev.row.no_figure":"No validation figure yet","dev.figure.validated":"Energy error {pct} % against real plug measurements","dev.figure.unvalidated":"Unvalidated: no validation has passed yet. Its estimates are provisional.","dev.val.heading":"Validation","dev.val.error":"Energy error","dev.val.basis.plug_session":"Measured in a plug session from {from} to {to}.","dev.val.basis.class_holdout":"Median of {peers} comparable plug devices (class {class}) over the latest 7-day holdout window.","dev.val.nde":"Normalised error (NDE)","dev.val.mae":"Mean absolute error","dev.val.baseline":"Baseline NDE (constant-power guess)","dev.val.events":"Plug events measured","dev.val.holdout":"Holdout window","dev.val.cutoff":"Trained up to","dev.val.unvalidated_heading":"Unvalidated","dev.val.unvalidated_body":"No plug measurement has confirmed this device yet, so its estimates are provisional.","dev.val.split":"Consistency check on the learning data: {pct} % energy difference. This is not measured accuracy.","drift.heading":"Drift","drift.none":"No drift detected.","drift.insufficient":"Not enough evidence to judge drift.","drift.since":"Since {date}","drift.reason.match_score_low":"Detections match the learned pattern less well than before.","drift.reason.edges_refused":"More steps than before are being refused.","drift.reason.validation_error_rising":"The error against real plug measurements is rising.","drift.reason.unknown":"Reason: {code}","report.heading":"Latest validation report","report.run_at":"Report from {when}","report.state.none":"No report","report.state.refused":"Refused","report.state.not_passed":"Measured, did not pass","report.state.passed":"Passed","report.none":"No validation report yet. Run the run_validation action in Home Assistant to create one.","report.refused":"The latest validation run was refused: {reason}","report.reason.no_shadow_set":"there is no learned data set to validate yet. Run learning first.","report.reason.grid_mismatch":"the meter's sample interval changed since learning.","report.reason.event_types_mismatch":"the enabled event types changed since learning.","report.reason.insufficient_data":"there is not enough data: at least {min_usable_days} usable days and {min_covered_holdout_days} covered holdout days are needed.","report.reason.unknown":"reason code {code}.","report.not_passed":"Plug devices measured: {n}. None passed the bars, so every estimate stays unvalidated.","report.passed":"Plug devices measured: {n}, passed: {p}.","report.classes_passed":"Classes passing: {p} of {n}","report.sessions_passed":"Sessions passed: {p} of {n}","report.show":"Show report details","report.hide":"Hide report details","report.classes":"Classes","report.classes_none":"No class has a figure.","report.col.class":"Class","report.col.peers":"Peers","report.col.passing":"Passing","report.col.median":"Median error","report.col.max":"Largest error","report.col.result":"Result","report.col.device":"Device","report.col.window":"Window","report.col.error":"Energy error","report.result.pass":"Passed","report.result.fail":"Did not pass","report.session_reason.insufficient_data":"Not enough data","report.session_reason.model_error":"Model error","report.session_reason.unknown":"reason code {code}.","report.sessions":"Plug sessions","report.sessions_none":"No plug sessions.","report.thresholds":"Pass bars","report.th.max_device_error_pct":"Largest energy error for a device","report.th.min_events_pass":"Plug events needed to pass","report.th.min_events_figure":"Plug events needed for a figure","report.th.min_usable_days":"Usable days needed","report.th.min_covered_holdout_days":"Covered holdout days needed","report.th.class_min_passing":"Passing peers needed per class","report.th.class_max_median_pct":"Largest class median error","report.th.class_max_peer_pct":"Largest single peer error","report.holdout":"Holdout window","report.cutoff":"Trained up to"};var Ar={"app.title":"PowerGuesser","nav.menu":"Seitenleiste öffnen","nav.back":"Zurück zu den Kandidaten","nav.refresh":"Kandidaten aktualisieren","common.na":"n. v.","common.loading":"Wird geladen","list.heading_count":"Kandidaten ({n})","list.note":"Sortiert nach dem Anteil der unerklärten Energie, den sie erklären. Die Werte sind lokale Konsistenzprüfungen, keine gemessene Genauigkeit.","list.truncated":"{shown} von {total} Kandidaten angezeigt.","candidate.unnamed":"Unbenannter Kandidat","row.share":"{pct} % der Restenergie","row.examples.one":"1 erfasstes Beispiel","row.examples.other":"{n} erfasste Beispiele","row.runs.one":"1 Lauf","row.runs.other":"{n} Läufe","chip.preview":"Vorschau","chip.capture":"Aus Erfassungen","chip.overlaps":"Überschneidet sich mit {device}","chip.overlaps_unknown":"Überschneidet sich mit einem bestätigten Gerät","chip.similar_dismissed":"Ähnlich zu einem verworfenen Kandidaten","chip.merged":"{n} zusammengeführt","chip.plug_session":"Steckdosen-Sitzung aktiv","detail.empty":"Kandidaten auswählen, um die Belege zu sehen.","detail.share_validated":"Erklärt {train} % der Restenergie (Training {train} %, Validierung {val} %)","detail.share_preview":"Erklärt {train} % der Restenergie","detail.examples.one":"Basiert auf 1 erfasstem Beispiel","detail.examples.other":"Basiert auf {n} erfassten Beispielen","detail.preview_note":"Vorschau, noch nicht validiert: basiert auf weniger als 21 Tagen Daten. Die Schätzungen sind vorläufig.","action.confirm":"Als Gerät bestätigen","action.rename":"Kandidat umbenennen","action.merge":"Kandidaten zusammenführen…","action.dismiss":"Kandidat verwerfen","evidence.heading":"Belege","evidence.caveat":"Heuristiken, keine Genauigkeit","evidence.pending":"Die Belege werden im Hintergrund berechnet. In einigen Minuten erneut prüfen.","evidence.pending_action":"Erneut prüfen","evidence.failed":"Belege nicht verfügbar, neuer Versuch beim nächsten Lernlauf.","ov.runs":"Läufe","ov.captured":"Erfasst","ov.first":"Erster Lauf","ov.last":"Letzter Lauf","ov.observed":"Beobachtete Tage","ov.observed_value":"{observed} von {days}","ov.tz":"Zeitzone","runs.heading":"Letzte Läufe, neueste zuerst","runs.none":"Noch keine Läufe","runs.col.when":"Zeitpunkt","runs.col.duration":"Dauer","runs.col.step":"Sprung","runs.col.energy":"Energie","runs.col.source":"Quelle","runs.source.detected":"Erkannt","runs.source.captured":"Erfasst","runs.source.captured_unmatched":"Erfasst, von der Erkennung nicht gefunden","runs.more":"…und {n} weitere","runs.show_all":"Alle {n} anzeigen","runs.show_less":"Weniger anzeigen","rhythm.heading":"Rhythmus","rhythm.too_few":"Noch zu wenige Läufe ({n} von {min} nötig)","rhythm.freq":"Häufigkeit","rhythm.freq_value":"etwa {perDay} pro Tag ({perWeek} pro Woche)","rhythm.tod":"Tageszeit","rhythm.tod_range":"meist {from}–{to}","rhythm.tod_none":"keine feste Tageszeit","rhythm.weekdays":"Wochentage","rhythm.weekdays_top":"meist {days}","rhythm.weekdays_flat":"über die Woche verteilt","rhythm.gap":"Typischer Abstand","rhythm.basis":"Aus {n} Läufen über {d} beobachtete Tage","profile.heading":"Profil","profile.step":"Typischer Sprung","profile.duration":"Typische Dauer","profile.per_run":"Energie pro Lauf","profile.per_day":"Energie pro Tag","profile.phase":"Phase","hints.heading":"Hinweise (Heuristik)","hints.none":"Keine ausgelöst","hint.few_runs":"Wenige Läufe ({n})","hint.wide_step_spread":"Sprunghöhe schwankt stark","hint.short_coverage":"Kurze Abdeckung ({d} beobachtete Tage)","hint.unknown":"Weiterer Hinweis ({code})","confirm.title":"Gerät bestätigen","confirm.body":"Beim Bestätigen entsteht ein Gerät mit Leistungs- und Energiesensoren, die PowerGuesser lokal schätzt.","confirm.field":"Gerätename","confirm.warn_preview":"Nicht validiert: Dieser Kandidat basiert auf weniger als 21 Tagen Daten. Seine Schätzungen sind vorläufig.","confirm.warn_gate":"Vorschau aus Erfassungen: {runs}; zum Bestätigen sind mindestens {required} nötig, oder „Trotzdem bestätigen“ ankreuzen.","runs_captured.one":"1 erfasster Lauf","runs_captured.other":"{n} erfasste Läufe","confirm.anyway":"Trotzdem bestätigen","confirm.cta":"Gerät bestätigen","confirm.cancel":"Bestätigung abbrechen","confirm.pending":"Wird bestätigt…","rename.title":"Kandidat umbenennen","rename.field":"Name","rename.first_seen":"Zuerst erkannt als: {label}","rename.cta":"Name speichern","rename.cancel":"Umbenennen abbrechen","rename.pending":"Name wird gespeichert…","name.invalid":"Einen Namen mit 1 bis 64 Zeichen ohne Steuerzeichen eingeben.","merge.title":"In {name} zusammenführen","merge.body":"Die ausgewählten Kandidaten werden in diesen zusammengeführt. Sie erscheinen nicht mehr in der Liste, und spätere Lernläufe ordnen sie diesem Kandidaten zu. Die gezeigten Anteile und Werte aktualisieren sich beim nächsten Lernlauf.","merge.field":"Kandidaten, die hier hinein zusammengeführt werden","merge.none_selected":"Mindestens einen Kandidaten auswählen.","merge.cta":"Kandidaten zusammenführen","merge.cancel":"Zusammenführen abbrechen","merge.pending":"Wird zusammengeführt…","dismiss.title":"{name} verwerfen?","dismiss.body":"Er verschwindet aus dieser Liste und kann hier nicht wiederhergestellt werden.","dismiss.cta":"Kandidat verwerfen","dismiss.cancel":"Kandidat behalten","dismiss.pending":"Wird verworfen…","toast.confirmed":"„{name}“ als Gerät bestätigt.","toast.renamed":"Umbenannt in „{name}“.","toast.merged":"Kandidaten in „{name}“ zusammengeführt.","toast.dismissed":"„{name}“ verworfen.","banner.reload_required":"PowerGuesser wurde aktualisiert. Die Seite neu laden, um die neue Version zu verwenden.","banner.reload_action":"Seite neu laden","banner.offline":"Verbindung zu Home Assistant unterbrochen. Aktionen sind bis zur Wiederherstellung nicht verfügbar.","banner.conflict":"Dieser Kandidat hat sich geändert oder ist nicht mehr verfügbar, weil ein Lernlauf ihn ersetzt hat. Liste neu laden und erneut versuchen.","banner.conflict_action":"Liste neu laden","error.generic":"Die Aktion ist fehlgeschlagen. Erneut versuchen. ({code})","error.not_loaded":"PowerGuesser läuft nicht. Die Integration neu laden und erneut versuchen.","error.load_heading":"Kandidaten konnten nicht geladen werden","error.load_body":"Prüfen, ob PowerGuesser geladen und die Verbindung zu Home Assistant aktiv ist, dann erneut versuchen.","error.retry":"Erneut versuchen","empty.heading":"Noch keine Kandidaten zur Prüfung","empty.body":"Zuerst einen Lernlauf starten. Kandidaten erscheinen hier, sobald ein Lernlauf wiederkehrende Lasten gefunden hat.","orphans.one":"1 erfasster Lauf hat kein Ziel mehr. Mit den PowerGuesser-Erfassungsaktionen neu zuordnen oder löschen.","orphans.other":"{n} erfasste Läufe haben kein Ziel mehr. Mit den PowerGuesser-Erfassungsaktionen neu zuordnen oder löschen.","forbidden.heading":"Administratorzugriff erforderlich","forbidden.body":"Nur Administratoren können PowerGuesser-Kandidaten prüfen.","chart.unit":"W","chart.gap_legend":"Keine Daten","traces.heading":"Leistungsverläufe","traces.intro":"Rohe Leistung rund um jeden Lauf, beginnend beim Einschaltsprung, um zu beurteilen, ob die Läufe einander ähneln.","traces.load":"Leistungsverläufe laden","traces.hide":"Leistungsverläufe ausblenden","traces.need_evidence":"Verfügbar, sobald die Belege bereit sind.","traces.view_multiples":"Einzelverläufe","traces.view_overlay":"Überlagerung","traces.shown":"{shown} von {total} gespeicherten Läufen angezeigt, neueste zuerst.","traces.all.one":"Der einzige gespeicherte Lauf wird angezeigt.","traces.all.other":"Alle {n} gespeicherten Läufe werden angezeigt.","traces.more.one":"1 weiteren laden","traces.more.other":"{n} weitere laden","traces.loading_more":"Wird geladen…","traces.scale":"Gleicher Maßstab in jedem Feld: 0 bis {x} seit dem Einschalten, 0 bis {y} W.","traces.axis_x":"Zeit seit dem Einschalten","traces.none":"Noch keine Läufe zum Anzeigen. Neue Läufe erscheinen hier, sobald PowerGuesser dieses Muster erneut erkennt.","traces.aged_tile":"Leistungsdaten sind aus dem Puffer gealtert","traces.aged_all":"Für keinen dieser Läufe sind noch Leistungsdaten im 90-Tage-Puffer vorhanden.","traces.gaps":"Datenlücke","traces.error":"Die Leistungsverläufe konnten nicht geladen werden.","traces.tile_label":"Lauf {when}: {duration}, {step}, Spitze {peak}","traces.overlay_label":"{n} Läufe überlagert, Spitze bis {peak}","heat.heading":"Wochentag und Uhrzeit","heat.caption.one":"1 erkannter Lauf nach Wochentag und Startstunde ({tz}). Erfasste Läufe, die die Erkennung verpasst hat, werden nicht mitgezählt.","heat.caption.other":"{n} erkannte Läufe nach Wochentag und Startstunde ({tz}). Erfasste Läufe, die die Erkennung verpasst hat, werden nicht mitgezählt.","heat.table_label":"Erkannte Läufe nach Wochentag und Startstunde","heat.corner":"Wochentag und Uhrzeit","heat.cell.one":"{day} {from}–{to}: 1 Lauf","heat.cell.other":"{day} {from}–{to}: {n} Läufe","heat.legend":"Läufe in dieser Stunde","heat.none":"Noch keine erkannten Läufe, daher gibt es nichts darzustellen. Die Heatmap füllt sich, sobald PowerGuesser Läufe erkennt.","heat.unavailable":"Die Heatmap ist erst verfügbar, wenn die Belege neu berechnet wurden.","tab.label":"Bereiche","tab.review":"Prüfung","tab.capture":"Erfassung","tab.devices":"Geräte","nav.refresh_tab":"Ansicht aktualisieren","nav.back_devices":"Zurück zu den Geräten","nav.back_compare":"Zurück zu {name}","group.candidates":"Kandidaten","group.devices":"Geräte","kind.switched":"Schaltend","kind.program":"Programm","compare.kind_candidate":"Kandidat","compare.kind_device":"Gerät","action.compare":"Vergleichen mit…","compare.title":"{name} vergleichen mit…","compare.body":"Einen Kandidaten oder ein bestätigtes Gerät auswählen.","compare.cta":"Vergleich anzeigen","compare.cancel":"Vergleich abbrechen","compare.none_selected":"Ein Element zum Vergleichen auswählen.","compare.empty":"Noch nichts zum Vergleichen vorhanden. Auf der Registerkarte Erfassung ein neues Gerät erfassen oder warten, bis PowerGuesser weitere Kandidaten findet.","compare.heading":"Vergleich","compare.change":"Vergleich ändern…","compare.close":"Vergleich schließen","compare.trace_heading":"Median-Leistungsverlauf","compare.legend.one":"{side}: {name}, 1 Lauf","compare.legend.other":"{side}: {name}, Median aus {n} Läufen","compare.band_note":"Band: 10. bis 90. Perzentil der Läufe (flächig für A, schraffiert für B).","compare.no_band":"Zu wenige Läufe für ein Band.","compare.no_trace":"Kein Verlauf verfügbar.","compare.aligned":"Am Einschaltsprung ausgerichtet.","compare.chart_label":"Median-Verläufe von {a} und {b}, am Einschaltsprung ausgerichtet","compare.diff_heading":"Unterschiede","compare.diff_note":"Unterschied ist B minus A.","compare.col_metric":"Messgröße","compare.col_diff":"Unterschied","compare.runs_per_day":"Läufe pro Tag","compare.pattern_heading":"Muster","compare.not_comparable":"nicht vergleichbar","compare.step_note":"Der Sprung eines schaltenden Geräts ist sein Einschaltsprung, der eines Programms sein Plateau; beide sind nicht vergleichbar.","compare.state_none":"Für {name} liegen noch keine Belege vor.","compare.state_pending":"Die Belege für {name} werden noch berechnet.","compare.state_failed":"Die Belege für {name} sind nicht verfügbar.","compare.error":"Der Vergleich konnte nicht geladen werden.","cap.heading":"Erfassung","cap.target.heading":"Erfassungsziel","cap.target.field":"Erfassen für","cap.target.choose":"Ziel auswählen","cap.target.new":"Neues Gerät…","cap.target.hint":"Das Ziel vor Vorschau oder Start auswählen, damit es nicht als sein eigener Zwilling gemeldet wird.","cap.live.heading":"Live-Erfassung","cap.live.idle":"Das Gerät einschalten, „Erfassung starten“ betätigen und nach dem Ausschalten „Erfassung beenden“ betätigen.","cap.start":"Erfassung starten","cap.start_pending":"Wird gestartet…","cap.stop":"Erfassung beenden","cap.stop_pending":"Wird beendet…","cap.cancel":"Erfassung abbrechen","cap.live.recording":"Aufnahme seit {time}. Nach dem Ausschalten des Geräts „Erfassung beenden“ betätigen. Sie endet nach {min} Min. von selbst.","cap.live.target_for":"Erfassung für {name}.","cap.live.settling":"Beendet. Das Abwarten des Ergebnisses dauert 1 bis 3 Minuten.","cap.live.state.recording":"Aufnahme läuft","cap.live.state.resolving":"Wird abgewartet","cap.live.state.done":"Abgeschlossen","cap.live.state.failed":"Fehlgeschlagen","cap.live.state.cancelled":"Abgebrochen","cap.live.state.interrupted":"Unterbrochen","cap.live.failed.no_off_edge":"Es wurde kein Ausschalten gefunden. Möglicherweise lief das Gerät noch, als die Erfassung endete.","cap.live.failed.no_edge_pair":"Es wurde kein Paar aus Ein- und Ausschalten gefunden.","cap.live.failed.timeout":"Die Erfassung ist abgelaufen und wurde automatisch beendet.","cap.live.failed.restart":"Home Assistant wurde während der Erfassung neu gestartet.","cap.live.failed.metered_or_flat":"Der Lauf ist bereits durch ein gemessenes Gerät abgedeckt und hinterlässt keinen Schritt in der unerklärten Leistung.","cap.live.failed.generic":"Die Erfassung wurde nicht abgeschlossen ({code}).","cap.live.busy_elsewhere":"Es ist bereits eine Erfassung offen. Vor einer neuen Erfassung beenden oder abbrechen.","cap.live.none":"Noch keine Erfassung. Eine Live-Erfassung starten, dann erscheint hier das abgeschlossene Ergebnis.","cap.err.invalid_window":"Das Ende muss nach dem Beginn liegen.","cap.err.future_end":"Das Ende liegt in der Zukunft.","cap.err.window_too_long":"Das Fenster ist länger als {max_hours} Stunden.","cap.err.too_short_for_rate":"Das Fenster ist kürzer als {min_seconds} Sekunden und für diesen Zähler zu kurz.","cap.err.interval_too_coarse":"Das Messintervall dieses Zählers ist zu grob, um Sprünge zu erkennen.","cap.err.outside_buffer":"Das Fenster liegt außerhalb der gespeicherten Leistungsdaten.","cap.err.across_gap":"Das Fenster enthält fehlende Leistungsdaten.","cap.err.ambiguous_local_time":"Diese Ortszeit kommt wegen einer Zeitumstellung zweimal vor. Eine Zeit außerhalb der doppelten Stunde wählen.","cap.err.nonexistent_local_time":"Diese Ortszeit gibt es wegen einer Zeitumstellung nicht.","cap.err.name":"Einen Gerätenamen für das neue Gerät eingeben.","cap.err.target":"Das Ziel existiert nicht mehr. Ein anderes auswählen.","cap.err.store_full":"Der Erfassungsspeicher ist voll mit Lernerfassungen. Zuerst eine löschen.","chart.empty":"Keine Leistungsdaten in diesem Zeitraum. Einen anderen Zeitraum wählen oder mit „Früher“ und „Später“ blättern.","chart.residual_name":"Unerklärte Leistung","chart.residual_summary":"Unerklärte Leistung, {from} bis {to}: {min} bis {max} W.","chart.residual_gaps.one":"1 Datenlücke.","chart.residual_gaps.other":"{n} Datenlücken.","chart.error":"Die Leistungsdaten konnten nicht geladen werden.","chart.loaded_at":"Geladen um {time}","chart.stale_buffer":"Der neueste Messwert stammt von {when}. PowerGuesser erhält derzeit möglicherweise keine Leistungsdaten.","win.heading":"Vergangenes Fenster auswählen","win.intro":"Den Zeitraum markieren, in dem das Gerät lief. PowerGuesser rastet auf die echten Ein- und Ausschaltsprünge ein.","win.range_label":"Zeitraum","win.earlier":"Früher","win.later":"Später","win.buffer_start":"Die gespeicherten Leistungsdaten beginnen {when}.","win.loading_range":"{range} wird geladen…","win.arm":"Fenster auswählen","win.disarm":"Auswahl beenden","win.armed_hint":"Über das Diagramm ziehen, um das Fenster zu markieren.","win.zoom_hint":"Einen Punkt im Diagramm auswählen, um auf 6 Stunden zu zoomen, dann das Fenster markieren.","win.start":"Fensterbeginn","win.end":"Fensterende","win.tz":"Zeiten in {tz}.","win.span":"Ausgewählt: {duration}","win.status_none":"Kein Fenster ausgewählt.","win.status_set":"Fenster ausgewählt: {from} bis {to}, {duration}. Griffe oder Zeiten anpassen, dann die Vorschau ansehen.","win.too_short_drag":"Die Auswahl war zu kurz. Einen längeren Bereich ziehen.","win.handle_start":"Griff für den Fensterbeginn","win.handle_end":"Griff für das Fensterende","win.clear":"Auswahl löschen","win.preview":"Eingerastetes Fenster ansehen","win.preview_pending":"Vorschau wird erstellt…","win.stale":"Das Fenster hat sich seit der Vorschau geändert. Vor dem Erstellen die Vorschau erneut ansehen.","win.legend_draft":"Ausgewähltes Fenster","result.heading_preview":"Vorschau des eingerasteten Fensters","result.heading_settled":"Letzte Erfassung","result.nothing_saved":"Es wird nichts gespeichert, bevor die Erfassung erstellt wird.","result.stale_chip":"Veraltet","result.resnap_chip":"Einrastung geändert","result.resnap":"Das eingerastete Fenster hat sich während der Prüfung geändert. Das neue Ergebnis prüfen, dann erneut erstellen.","result.verdict.clean":"Sauber","result.verdict.contaminated":"Verunreinigt","result.verdict.ambiguous":"Mehrdeutig","result.verdict.none":"Kein Paar gefunden","result.verdict_text.clean":"Ein klares Paar aus Ein- und Ausschalten. Es kann PowerGuesser etwas beibringen.","result.verdict_text.contaminated":"Es wird wegen der folgenden Punkte nicht zum Lernen verwendet.","result.verdict_text.ambiguous":"Zwei Paare passen etwa gleich gut, daher wird es nicht zum Lernen verwendet. Ein engeres Fenster um den gemeinten Lauf zeichnen.","result.flag.inside_edges":"Innerhalb des Laufs gibt es weitere Sprünge.","result.flag.magnitude_mismatch":"Ein- und Ausschaltsprung unterscheiden sich in der Größe.","result.flag.timing_pm_1_sample":"Der Zeitpunkt ist um etwa einen Messwert unsicher.","result.on":"Eingeschaltet","result.off":"Ausgeschaltet","result.window_echo":"Gewähltes Fenster: {from} bis {to}","result.similar_heading":"Am ähnlichsten","result.similar_none":"Nichts Ähnliches gefunden.","result.twin":"Fast identisch","result.twin_text":"Das sieht genauso aus wie {name}. Es kann trotzdem erstellt werden.","result.earlier.one":"1 früherer Lauf in den letzten {days} Tagen sieht so aus.","result.earlier.other":"{n} frühere Läufe in den letzten {days} Tagen sehen so aus.","result.earlier_unavailable":"Frühere Läufe konnten nicht gezählt werden.","result.teaching_yes":"Wird zum Lernen verwendet.","result.teaching_no":"Wird nicht zum Lernen verwendet.","result.target_gone":"Das Ziel dieser Erfassung existiert nicht mehr. Neu zuordnen oder löschen.","result.create":"Erfassung erstellen","result.create_pending":"Wird erstellt…","result.create_none_hint":"Nichts zu speichern: Es wurde kein Paar gefunden.","result.created":"Gespeichert. Es erscheint jetzt unter Prüfung als „{name}“.","result.open_review":"Prüfung öffnen","result.delete":"Erfassung löschen","result.reassign":"Erfassung neu zuordnen…","capdel.title":"Diese Erfassung löschen?","capdel.body":"Sie wird aus PowerGuesser entfernt und lernt nichts mehr. Die Leistungsdaten bleiben unverändert.","capdel.cta":"Erfassung löschen","capdel.cancel":"Erfassung behalten","capdel.pending":"Wird gelöscht…","capre.title":"Erfassung neu zuordnen","capre.body":"Das Ziel auswählen, dem diese Erfassung beigebracht werden soll.","capre.cta":"Erfassung neu zuordnen","capre.cancel":"Zuordnung behalten","capre.pending":"Wird neu zugeordnet…","toast.capture_created":"Erfassung für „{name}“ gespeichert.","toast.capture_deleted":"Erfassung gelöscht.","toast.capture_reassigned":"Erfassung „{name}“ neu zugeordnet.","dev.heading_count":"Geräte ({n})","dev.note":"Bestätigte Geräte mit Validierungs- und Drift-Status. Nur Lesezugriff.","dev.empty.heading":"Noch keine bestätigten Geräte","dev.empty.body":"Einen Kandidaten unter Prüfung bestätigen, dann erscheint er hier.","dev.error_heading":"Geräte konnten nicht geladen werden","dev.detail_empty":"Ein Gerät auswählen, um Details zu sehen.","dev.chip.unvalidated":"Nicht validiert","dev.chip.validated_session":"Validiert (Steckdosen-Sitzung)","dev.chip.validated_class":"Validiert (Vergleichssteckdosen)","dev.chip.drift":"Drift erkannt","dev.row.error":"Energiefehler {pct} %","dev.row.no_figure":"Noch keine Validierungswerte","dev.figure.validated":"Energiefehler {pct} % gegenüber echten Steckdosenmessungen","dev.figure.unvalidated":"Nicht validiert: Es hat noch keine Validierung bestanden. Die Schätzungen sind vorläufig.","dev.val.heading":"Validierung","dev.val.error":"Energiefehler","dev.val.basis.plug_session":"Gemessen in einer Steckdosen-Sitzung von {from} bis {to}.","dev.val.basis.class_holdout":"Median von {peers} vergleichbaren Steckdosengeräten (Klasse {class}) im letzten 7-Tage-Prüfzeitraum.","dev.val.nde":"Normierter Fehler (NDE)","dev.val.mae":"Mittlerer absoluter Fehler","dev.val.baseline":"Basis-NDE (Konstantleistungs-Schätzung)","dev.val.events":"Gemessene Steckdosen-Ereignisse","dev.val.holdout":"Prüfzeitraum (Holdout)","dev.val.cutoff":"Trainiert bis","dev.val.unvalidated_heading":"Nicht validiert","dev.val.unvalidated_body":"Noch keine Steckdosenmessung hat dieses Gerät bestätigt, daher sind seine Schätzungen vorläufig.","dev.val.split":"Konsistenzprüfung auf den Lerndaten: {pct} % Energieabweichung. Das ist keine gemessene Genauigkeit.","drift.heading":"Drift","drift.none":"Kein Drift erkannt.","drift.insufficient":"Nicht genug Belege, um Drift zu beurteilen.","drift.since":"Seit {date}","drift.reason.match_score_low":"Erkennungen passen schlechter zum gelernten Muster als zuvor.","drift.reason.edges_refused":"Mehr Sprünge als zuvor werden abgelehnt.","drift.reason.validation_error_rising":"Der Fehler gegenüber echten Steckdosenmessungen steigt.","drift.reason.unknown":"Grund: {code}","report.heading":"Letzter Validierungsbericht","report.run_at":"Bericht vom {when}","report.state.none":"Kein Bericht","report.state.refused":"Abgelehnt","report.state.not_passed":"Gemessen, nicht bestanden","report.state.passed":"Bestanden","report.none":"Noch kein Validierungsbericht. Die Aktion run_validation in Home Assistant ausführen, um einen zu erstellen.","report.refused":"Der letzte Validierungslauf wurde abgelehnt: {reason}","report.reason.no_shadow_set":"es gibt noch keinen gelernten Datensatz zum Validieren. Zuerst einen Lernlauf starten.","report.reason.grid_mismatch":"das Messintervall des Zählers hat sich seit dem Lernen geändert.","report.reason.event_types_mismatch":"die aktivierten Ereignistypen haben sich seit dem Lernen geändert.","report.reason.insufficient_data":"es sind zu wenig Daten vorhanden: mindestens {min_usable_days} nutzbare Tage und {min_covered_holdout_days} abgedeckte Prüftage nötig.","report.reason.unknown":"Grundcode {code}.","report.not_passed":"Gemessene Steckdosengeräte: {n}. Keines hat die Schwellen bestanden, daher bleiben alle Schätzungen nicht validiert.","report.passed":"Gemessene Steckdosengeräte: {n}, bestanden: {p}.","report.classes_passed":"Bestandene Klassen: {p} von {n}","report.sessions_passed":"Bestandene Sitzungen: {p} von {n}","report.show":"Berichtsdetails anzeigen","report.hide":"Berichtsdetails ausblenden","report.classes":"Klassen","report.classes_none":"Für keine Klasse liegt ein Wert vor.","report.col.class":"Klasse","report.col.peers":"Vergleichsgeräte","report.col.passing":"Bestanden","report.col.median":"Medianfehler","report.col.max":"Größter Fehler","report.col.result":"Ergebnis","report.col.device":"Gerät","report.col.window":"Zeitraum","report.col.error":"Energiefehler","report.result.pass":"Bestanden","report.result.fail":"Nicht bestanden","report.session_reason.insufficient_data":"Zu wenig Daten","report.session_reason.model_error":"Modellfehler","report.session_reason.unknown":"Grundcode {code}.","report.sessions":"Steckdosen-Sitzungen","report.sessions_none":"Keine Steckdosen-Sitzungen.","report.thresholds":"Schwellen","report.th.max_device_error_pct":"Größter Energiefehler eines Geräts","report.th.min_events_pass":"Steckdosen-Ereignisse zum Bestehen","report.th.min_events_figure":"Steckdosen-Ereignisse für einen Wert","report.th.min_usable_days":"Nötige nutzbare Tage","report.th.min_covered_holdout_days":"Nötige abgedeckte Prüftage","report.th.class_min_passing":"Nötige bestandene Vergleichsgeräte je Klasse","report.th.class_max_median_pct":"Größter Medianfehler einer Klasse","report.th.class_max_peer_pct":"Größter Einzelfehler eines Vergleichsgeräts","report.holdout":"Prüfzeitraum (Holdout)","report.cutoff":"Trainiert bis"};var Di={en:He,de:Ar};function Be(i){if(!i)return"en";let r=i.toLowerCase();return r==="de"||r.startsWith("de-")||r.startsWith("de_")?"de":"en"}function Pi(i,r){return r?i.replace(/\{(\w+)\}/g,(e,t)=>{let n=r[t];return n===void 0?e:String(n)}):i}function a(i,r,e){let n=Di[i][r]??He[r]??r;return Pi(n,e)}function A(i,r,e,t){let n=new Intl.PluralRules(i).select(e),s=`${r}.${n}`,l=s in He?s:`${r}.other`;return a(i,l,{...t,n:e})}function Mr(i){try{return new URL(i,import.meta.url).searchParams.get("v")}catch{return null}}function zr(i,r){return i.api_version!==r.apiVersion?!0:r.bundleHash&&i.bundle_hash?r.bundleHash!==i.bundle_hash:!1}function pt(i,r){let e=new Intl.DateTimeFormat("en-US",{timeZone:i,hourCycle:"h23",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"}).formatToParts(new Date(r)),t={};for(let l of e)l.type!=="literal"&&(t[l.type]=l.value);let n=Date.UTC(Number(t.year),Number(t.month)-1,Number(t.day),Number(t.hour),Number(t.minute),Number(t.second)),s=Math.floor(r/1e3)*1e3;return n-s}function ut(i,r){let e=new Intl.DateTimeFormat("en-US",{timeZone:r,hourCycle:"h23",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"}).formatToParts(new Date(i)),t={};for(let n of e)n.type!=="literal"&&(t[n.type]=n.value);return Date.UTC(Number(t.year),Number(t.month)-1,Number(t.day),Number(t.hour),Number(t.minute),Number(t.second))}var Ai=/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:Z)?$/;function ht(i,r){let e=Ai.exec(i.trim());if(e===null)return[];let[,t,n,s,l,d,p]=e,u=Date.UTC(Number(t),Number(n)-1,Number(s),Number(l),Number(d),Number(p??"0")),m=new Set([pt(r,u-432e5),pt(r,u+432e5),pt(r,u)]),v=[];for(let y of m){let x=u-y;ut(x,r)===u&&!v.includes(x)&&v.push(x)}return v.sort((y,x)=>y-x)}function Mi(i,r){let e=ht(i,r);return e.length===1?{kind:"ok",ms:e[0]}:e.length>1?{kind:"ambiguous",ms:null}:{kind:"nonexistent",ms:null}}function zi(i,r){let e=new Intl.DateTimeFormat("en-US",{timeZone:r,hourCycle:"h23",hour:"2-digit",minute:"2-digit"}).formatToParts(new Date(i)),t={};for(let n of e)n.type!=="literal"&&(t[n.type]=n.value);return{hour:Number(t.hour),minute:Number(t.minute)}}function qr(i,r){let{hour:e,minute:t}=zi(i,r);return e===0&&t===0}function ye(i,r){if(i==null||Number.isNaN(Number(i)))return null;let e={};for(let t of new Intl.DateTimeFormat("en-US",{timeZone:r,hourCycle:"h23",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"}).formatToParts(new Date(Number(i))))t.type!=="literal"&&(e[t.type]=t.value);return`${e.year}-${e.month}-${e.day}T${e.hour}:${e.minute}:${e.second}`}function xe(i,r,e,t){let n=Math.max(1,Math.round(t))*6e4,s=ut(i,e),l=ut(r,e),d=[],p=Math.ceil(s/n)*n;for(;p<=l;p+=n){let u=new Date(p),m=`${String(u.getUTCFullYear()).padStart(4,"0")}-${String(u.getUTCMonth()+1).padStart(2,"0")}-${String(u.getUTCDate()).padStart(2,"0")}T${String(u.getUTCHours()).padStart(2,"0")}:${String(u.getUTCMinutes()).padStart(2,"0")}`,v=Mi(m,e);v.ms!==null&&d.push(v.ms)}return d}var we=[1,2,5,10,15,30,60,120,180,360],qi=42;function gt(i,r){if(r<=0||i<=0)return we[we.length-1];for(let e of we)if(i*e*6e4/r>=qi)return e;return we[we.length-1]}var ke=3e4,Ni=8;function Se(i,r=ke){return Math.round(i/r)*r}function mt(i,r,e){let t=e.to-e.from;return r<=0?e.from:e.from+i/r*t}function de(i,r,e){let t=e.to-e.from;return t<=0?0:(i-e.from)/t*r}function Nr(i,r,e,t){if(Math.abs(r-i)<Ni)return null;let n=Math.max(t.from,Math.min(t.to,Se(mt(i,e,t)))),s=Math.max(t.from,Math.min(t.to,Se(mt(r,e,t)))),l=Math.min(n,s),d=Math.max(n,s);return{start:{ms:l,typed:null},end:{ms:d,typed:null}}}function $e(i,r,e,t){let n=Se(e);if(r==="start"){let d=i.end.ms===null?t.to:i.end.ms-ke;return{start:{ms:Math.max(t.from,Math.min(n,d)),typed:null},end:i.end}}let s=i.start.ms===null?t.from:i.start.ms+ke,l=Math.min(t.to,Math.max(n,s));return{start:i.start,end:{ms:l,typed:null}}}function Hr(i,r,e,t,n){return $e(i,r,mt(e,t,n),n)}function Br(i,r,e){if(i===null||i.start.ms===null||i.end.ms===null)return null;let t=de(i.start.ms,r,e),n=de(i.end.ms,r,e);return{x:Math.min(t,n),w:Math.abs(n-t),startX:t,endX:n}}function Kr(i,r,e,t,n){let s=e==="start"?t.start:t.end;if(s.ms===null)return t;let l=r?10*ke:ke;switch(i){case"ArrowLeft":return $e(t,e,s.ms-l,n);case"ArrowRight":return $e(t,e,s.ms+l,n);case"Home":return $e(t,e,n.from,n);case"End":return $e(t,e,n.to,n);default:return t}}function Ur(i,r){let e=i.trim();if(e==="")return{ms:null,typed:""};let t=ht(e,r);if(t.length===0)return{ms:null,typed:e};if(t.length>1)return{ms:Se(t[0]),typed:e};let n=Se(t[0]);return{ms:n,typed:ye(n,r)??e}}function Ee(i){return i.typed!==null?i.typed:i.ms===null?"":new Date(i.ms).toISOString()}function Vr(i){return i.start.ms===null||i.end.ms===null?null:i.end.ms-i.start.ms}function Ir(i,r){let e=i.start.ms,t=i.end.ms;if(e===null||t===null)return null;let n=r.to-r.from;return e<r.from?e+n:t>r.to?t:null}function Or(i){return i.callWS({type:"powerguesser/info"})}function Wr(i,r,e){return i.callWS({type:"powerguesser/compare",a:r,b:e})}function Fr(i){return i.callWS({type:"powerguesser/devices/list"})}function Gr(i,r){return i.callWS({type:"powerguesser/devices/detail",uuid:r})}function Zr(i){return i.callWS({type:"powerguesser/devices/report"})}function jr(i,r,e){return i.callWS({type:"powerguesser/traces",target:r,starts:[...e]})}var Hi=["conflict","name_invalid","preview_needs_runs","invalid_request","not_loaded","unauthorized"];function Xr(i){return i.callWS({type:"powerguesser/review/list"})}function Yr(i,r){return i.callWS({type:"powerguesser/review/candidate",signature_id:r})}function Jr(i,r,e,t){return i.callWS({type:"powerguesser/review/confirm",signature_id:r.signature_id,expect:r.expect,name:e,override:t})}function Qr(i,r,e){return i.callWS({type:"powerguesser/review/rename",signature_id:r.signature_id,expect:r.expect,name:e})}function en(i,r){return i.callWS({type:"powerguesser/review/dismiss",signature_id:r.signature_id,expect:r.expect})}function tn(i,r,e){return i.callWS({type:"powerguesser/review/merge",signature_id:r.signature_id,expect:r.expect,sources:e.map(t=>({signature_id:t.signature_id,expect:t.expect}))})}function N(i){if(i&&typeof i=="object"){let r=i.code;if(typeof r=="string"&&r)return r;let e=i.error;if(e&&typeof e.code=="string"&&e.code)return e.code}return"unknown"}function V(i){let r=N(i);return Hi.includes(r)?r:"unknown"}function rn(i){return i.callWS({type:"powerguesser/capture/state"})}function nn(i,r,e){return i.callWS({type:"powerguesser/capture/start",target_type:r,target:e})}function an(i,r){let e={type:"powerguesser/capture/stop"};return r!==void 0&&(e.capture_id=r),i.callWS(e)}function sn(i,r){let e={type:"powerguesser/capture/cancel"};return r!==void 0&&(e.capture_id=r),i.callWS(e)}function on(i,r){return i.callWS({type:"powerguesser/capture/trace",capture_id:r})}function ln(i,r){return i.callWS({type:"powerguesser/capture/delete",capture_id:r})}function dn(i,r,e,t){return i.callWS({type:"powerguesser/capture/reassign",capture_id:r,target_type:e,target:t})}function cn(i,r,e){let t={type:"powerguesser/capture/residual",range_s:r};return e!==void 0&&(t.end_ms=e),i.callWS(t)}function pn(i,r,e,t){return i.callWS({type:"powerguesser/capture/preview",start:Ee(r.start),end:Ee(r.end),target_type:e,target:t})}function un(i,r,e,t,n){return i.callWS({type:"powerguesser/capture/create",start:Ee(r.start),end:Ee(r.end),target_type:e,target:t,expect_rise_ms:n.rise_ms,expect_fall_ms:n.fall_ms})}function Ke(i){switch(i){case"invalid_name":return"cap.err.name";case"target_unknown":case"target_ambiguous":return"cap.err.target";case"store_full":return"cap.err.store_full";case"already_open":return"cap.live.busy_elsewhere";case"invalid_window":return"cap.err.invalid_window";case"future_end":return"cap.err.future_end";case"window_too_long":return"cap.err.window_too_long";case"too_short_for_rate":return"cap.err.too_short_for_rate";case"interval_too_coarse":return"cap.err.interval_too_coarse";case"outside_buffer":return"cap.err.outside_buffer";case"across_gap":return"cap.err.across_gap";case"ambiguous_local_time":return"cap.err.ambiguous_local_time";case"nonexistent_local_time":return"cap.err.nonexistent_local_time";default:return null}}function hn(i){switch(i){case"no_off_edge":return"cap.live.failed.no_off_edge";case"no_edge_pair":return"cap.live.failed.no_edge_pair";case"timeout":return"cap.live.failed.timeout";case"restart":return"cap.live.failed.restart";case"metered_or_flat":return"cap.live.failed.metered_or_flat";default:return"cap.live.failed.generic"}}function gn(i,r){return i===null?!1:i.kind==="new_device"?r.trim().length>0:!0}function mn(i,r,e){return i==="resolving"&&r&&e}function ft(i,r){let e=i===null?"none":`${i.start.ms??"?"}>${i.start.typed??""}`,t=i===null?"none":`${i.end.ms??"?"}>${i.end.typed??""}`,n=r===null?"none":r.kind==="new_device"?`new:${r.name}`:`${r.kind}:${r.id}`;return`${e}~${t}~${n}`}function fn(i,r){return i!==null&&i!==r}function vn(i,r,e){return e?i===null?"cap.target.hint":r===null||r.start.ms===null||r.end.ms===null?"win.status_none":null:"banner.offline"}function bn(i,r,e,t,n,s){return!(!t||e||r||i===null||i==="none"||n===null||n.kind==="new_device"&&s.trim().length===0)}function _n(i,r){if(r!=null)return V(r)==="conflict"?{kind:"conflict"}:{kind:"error",key:"error.generic",params:{code:N(r)}};if(i===null)return{kind:"error",key:"error.generic",params:{code:"unknown"}};if(i.ok)return{kind:"saved",capture:i.capture};let e=i.refused;if(e.code==="resnap"&&i.preview)return{kind:"resnap",preview:i.preview};let t=Ke(e.code);return t!==null?{kind:"error",key:t,params:e.details}:{kind:"error",key:"error.generic",params:{code:e.code}}}function wn(i,r,e){let t=["review","capture","devices"],n=t.length-1;if(r==="Home")return t[0];if(r==="End")return t[n];let s=t.indexOf(i);return r==="ArrowRight"?t[(s+(e?-1:1)+t.length)%t.length]:r==="ArrowLeft"?t[(s+(e?1:-1)+t.length)%t.length]:i}function yn(i,r){return i===!0||r==="always_hidden"}function Ue(i){let{rows:r,loading:e,error:t}=i;return t==="unauthorized"?{kind:"forbidden",busy:!1,rows:r??[]}:t==="not_loaded"?{kind:"not_loaded",busy:!1,rows:r??[]}:r===null?e?{kind:"loading",busy:!0,rows:[]}:t?{kind:"error",busy:!1,rows:[]}:{kind:"loading",busy:!0,rows:[]}:{kind:r.length===0?"empty":"populated",busy:e,rows:r}}function vt(i,r){return r&&i.length>0?i[0]:null}function xn(i){return i==="conflict"?{banner:"conflict"}:{error:{key:"error.generic",code:i}}}function bt(i,r,e){return i!==null&&r.includes(i)?{select:i,backToList:!1}:e?{select:r.length>0?r[0]:null,backToList:!1}:{select:null,backToList:!0}}function $n(i){if(i===null)return{close:!0,refetch:!0};switch(i){case"conflict":return{close:!0,banner:"conflict"};case"name_invalid":return{close:!1,field:"name.invalid"};case"preview_needs_runs":return{close:!1,showGate:!0};case"not_loaded":return{close:!1,alert:"error.not_loaded"};case"unauthorized":return{close:!1,alert:"forbidden.heading"};default:return{close:!1,alert:"error.generic",code:i}}}function kn(i,r){return`${i}.${r?"pending":"cta"}`}function _t(i,r){return!i}function Ve(i){return i.trim().length===0}function Sn(i){return i==null?{tooFew:!0}:{tooFew:!1,tod:i.tod===null||i.tod===void 0?"rhythm.tod_none":"rhythm.tod_range",weekdays:i.weekdays.length===0?"rhythm.weekdays_flat":"rhythm.weekdays_top"}}function En(i){return i>1}function Cn(i,r,e){let t=new Set(r);return i.filter(n=>t.has(n.signature_id)&&n.signature_id!==e).map(n=>({signature_id:n.signature_id,expect:n.expect}))}function Ln(i,r,e){return[...i,...r].filter(t=>!(t.kind===e.kind&&t.id===e.id))}function Rn(i){return i!==null}var Tn="cancel";function Dn(i){let r=[];return i.reloadRequired&&r.push("reload_required"),i.offline&&r.push("offline"),i.conflict&&r.push("conflict"),i.actionError&&r.push("action_error"),r}function Ce(i){return!i.connected||i.pending}function Pn(i){return i?"action_error_banner":"list_error"}function wt(i){switch(i){case"confirm":return"toast.confirmed";case"rename":return"toast.renamed";case"merge":return"toast.merged";case"dismiss":return"toast.dismissed";case"capdel":return"toast.capture_deleted";case"capre":return"toast.capture_reassigned"}}var An="cancel";function Bi(i,r,e){if(e.length===0)return null;if(e.includes(r))return r;let t=i.indexOf(r);if(t<0)return e[0];let n=Math.min(t,e.length-1);return e[t]??e[n]??null}function Mn(i,r){let e=Bi(r.previousIds,r.removedId,r.currentIds);return i==="rename"&&e===r.removedId?{select:e,backToList:!1,focus:"rename"}:r.wide?{select:e,backToList:!1,focus:e===null?"heading":"row"}:{select:e,backToList:!0,focus:e===null?"heading":"row"}}function te(i){let r=Math.floor(i);return i-r===.5?r%2===0?r:r+1:Math.round(i)}function Ki(i){return i==="de"?",":"."}function Ui(i,r,e){return r.toFixed(e).replace(".",Ki(i))}function z(i){if(i==null)return null;let r=Number(i);if(r<60)return"<1 min";let e=te(r/60);if(e<60)return`${e} min`;let t=Math.floor(e/60),n=e-t*60;return`${t} h ${n} min`}function K(i,r){if(r==null)return null;let e=te(Number(r));return e>=1e3?`${Ui(i,e/1e3,2)} kWh`:`${e} Wh`}function Re(i){if(i==null)return null;let r=Number(i),e=te(r/60);if(e<60)return`${e} min`;let t=te(r/3600);if(t<48)return`${t} h`;let n=Math.floor(t/24),s=t-n*24;return`${n} d ${s} h`}function ce(i){if(i==null)return null;let r=Number(i);if(Number.isNaN(r))return null;let t=(Math.trunc(r)%1440+1440)%1440,n=String(Math.floor(t/60)).padStart(2,"0"),s=String(t%60).padStart(2,"0");return`${n}:${s}`}function D(i,r,e){if(i==null||Number.isNaN(Number(i)))return null;let t=new Intl.DateTimeFormat(e,{timeZone:r,weekday:"short",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(new Date(Number(i))),n={};for(let s of t)s.type!=="literal"&&(n[s.type]=s.value);return`${n.weekday} ${n.year}-${n.month}-${n.day} ${n.hour}:${n.minute}`}function zn(i,r){if(i==null||Number.isNaN(Number(i)))return null;let e=Le(new Intl.DateTimeFormat("en",{timeZone:r,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date(Number(i))));return`${e.year}-${e.month}-${e.day}`}function G(i,r,e,t){if(i==null||r===null||r===void 0||Number.isNaN(Number(i))||Number.isNaN(Number(r)))return null;let n=new Intl.DateTimeFormat(t,{timeZone:e,weekday:"short",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}),s=Le(n.formatToParts(new Date(Number(i)))),l=Le(n.formatToParts(new Date(Number(r)))),d=`${s.year}-${s.month}-${s.day}`,p=`${l.year}-${l.month}-${l.day}`,u=s.weekday.replace(/\.$/,"");return d===p?`${u} ${d} ${s.hour}:${s.minute} – ${l.hour}:${l.minute}`:`${d} ${s.hour}:${s.minute} – ${p} ${l.hour}:${l.minute}`}function Le(i){let r={};for(let e of i)e.type!=="literal"&&(r[e.type]=e.value);return r}function re(i,r){return r==null?null:new Intl.NumberFormat(i,{minimumFractionDigits:1,maximumFractionDigits:1,useGrouping:!1}).format(Number(r)*100)}function L(i,r,e){return r==null?null:new Intl.NumberFormat(i,{minimumFractionDigits:e,maximumFractionDigits:e,useGrouping:!1}).format(Number(r))}function H(i){return i==null?null:`+${te(Number(i))} W`}function qn(i,r,e){if(r==null)return null;let t=Number(r);if(Number.isNaN(t))return null;let n=Math.abs(t),s=e(n);return s===null?null:t===0||s===e(0)?s:`${t<0?"−":"+"}${s}`}function Z(i,r){let e=new Intl.DateTimeFormat(i,{weekday:"short",timeZone:"UTC"});return r.map(t=>e.format(new Date(Date.UTC(2024,0,1+(Number(t)||0))))).join(", ")}function T(i,r){if(i==null||Number.isNaN(Number(i)))return null;let e=Le(new Intl.DateTimeFormat("en",{timeZone:r,hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"}).formatToParts(new Date(Number(i))));return`${e.hour}:${e.minute}:${e.second}`}function Ie(i,r,e){if(i==null||Number.isNaN(Number(i)))return null;let t=Le(new Intl.DateTimeFormat(e,{timeZone:r,weekday:"short",month:"2-digit",day:"2-digit"}).formatToParts(new Date(Number(i))));return`${t.weekday.replace(/\.$/,"")} ${t.month}-${t.day}`}var M={left:44,right:12,top:12,bottom:28},yt=96;function Kn(i,r){let e=Math.max(1,r-M.left-M.right);if(i==="tile")return{w:Math.max(1,r),h:yt};let t=r>=540?200-M.top-M.bottom:176-M.top-M.bottom;return{w:e,h:t}}function j(i){if(!(i>0))return 1;let r=Math.pow(10,Math.floor(Math.log10(i)));for(let e of[1,2,2.5,5,10])if(i<=e*r)return e*r;return 10*r}function ie(i,r,e=0){let t=[];for(let n=0;n<=r;n+=1)t.push(e+(i-e)*n/r);return t}function Un(i,r){let e=j(r);return{lo:i<0?-j(-i):0,hi:e}}var Vi={s:[5,10,15,30,60,120,300,600],min:[60,120,300,600,900,1800],h:[1800,3600,5400,7200,10800,21600,43200,86400,172800]};function Oe(i,r){let e=Math.max(1,i),t=e<6e5?"s":e<108e5?"min":"h",n=r>=540?7:5,s=Vi[t],l=s[s.length-1];for(let p of s)if(Math.floor(e/(p*1e3))+1<=n){l=p;break}let d=[];for(let p=0;p<=e;p+=l*1e3)d.push(p);return{unit:t,ticks:d}}var Ii={s:1e3,min:6e4,h:36e5};function We(i,r,e){let t=i/Ii[r];return L(e,t,Number.isInteger(t)?0:1)??""}function Te(i){let r=i.step_ms,e=[];if(i.k<=1){for(let n=0;n<i.w.length;n+=1)e.push({t:n*r,w:i.w[n]});return e}let t=i.k*r;for(let n=0;n*2<i.w.length;n+=1)e.push({t:(n+.25)*t,w:i.w[2*n]}),e.push({t:(n+.75)*t,w:i.w[2*n+1]});return e}function pe(i){return(Math.round(i*100)/100).toString()}function ae(i){let r="",e=!1;for(let t of i){if(t===null){e=!1;continue}r+=`${e?"L":"M"}${pe(t.x)} ${pe(t.y)} `,e=!0}return r.trim()}function Fe(i,r,e){let t=[];if(r<=0||e<=0)return t;let n=d=>d/r*e,s=null,l=!1;for(let d of i){if(d.w===null){l=!0;continue}if(l&&s!==null){let p=n(s),u=n(d.t)-p;u>4&&t.push({x:p,w:u})}l=!1,s=d.t}return t}function Vn(i,r){return Math.max(0,Math.min(8,i-r))}function In(i,r){return i.slice(r,r+8)}function xt(i,r){return i.k<=1?r*i.step_ms:(Math.floor(r/2)+(r%2===1?.75:.25))*i.k*i.step_ms}function On(i,r){return i.k<=1?r*i.step_ms:(r+.5)*i.k*i.step_ms}function Wn(i,r,e,t){let n=Math.min(i.length,r.length),s="",l=[],d=[],p=()=>{if(l.length>=2){let u=[...d].reverse();s+=`M${l.join(" L ")} L${u.join(" L ")} Z `}l=[],d=[]};for(let u=0;u<n;u+=1){let m=i[u],v=r[u];if(m===null||v===null){p();continue}l.push(`${pe(e(u))} ${pe(t(v))}`),d.push(`${pe(e(u))} ${pe(t(m))}`)}return p(),s.trim()}function $t(i){if(i===null)return null;let r=null;for(let e of i)e!==null&&(r=r===null?e:Math.max(r,e));return r}function kt(i){let r=0;for(let e=0;e<i.median.length;e+=1)i.median[e]!==null&&(r=e);return xt(i,r)}var ne={left:44,right:12,top:24,bottom:28},Nn={wide:160,narrow:144};function Fn(i){let r=Math.max(1,i-ne.left-ne.right),e=i>=540?Nn.wide:Nn.narrow;return{w:r,h:Math.max(1,e-ne.top-ne.bottom)}}function Ge(i){let r=i.step_ms,e=[];if(i.k<=1){for(let n=0;n<i.w.length;n+=1)e.push({t:i.start_ms+n*r,w:i.w[n]});return e}let t=i.k*r;for(let n=0;n*2<i.w.length;n+=1)e.push({t:i.start_ms+(n+.25)*t,w:i.w[2*n]}),e.push({t:i.start_ms+(n+.75)*t,w:i.w[2*n+1]});return e}function Ze(i,r,e,t){let n=e-r;return n<=0?0:(i-r)/n*t}var I={left:44,right:12,top:12,bottom:40},Hn={wide:240,narrow:200};function St(i){let r=Math.max(1,i-I.left-I.right),e=i>=540?Hn.wide:Hn.narrow;return{w:r,h:Math.max(1,e-I.top-I.bottom)}}var Gn=21600;function De(i){return i===3600||i===21600}function Zn(i,r){return Math.hypot(i,r)<8}function jn(i,r,e){let n=(r??-1/0)+216e5;return Math.min(Math.max(i+108e5,n),e)}function Et(i,r){return r!==null&&i>r}function Xn(i,r){return i<r}function Oi(i,r){let e=r>=484;switch(i){case 3600:return e?10:20;case 21600:return e?60:120;case 86400:return e?180:360;case 604800:return e?1440:2880;default:return e?60:120}}var Bn={clock:34,day:58};function Wi(i,r,e,t){if(i.length<2||r<=0)return[...i];let n=1/0;for(let s=1;s<i.length;s+=1)n=Math.min(n,e*(i[s]-i[s-1])/r);return n>=t+8?[...i]:i.filter((s,l)=>l%2===0)}function Yn(i,r,e,t){let n=Math.max(1,r*1e3),s=Oi(r,e),l=xe(i-n,i,t,s),d=r===604800?Bn.day:Bn.clock;return Wi(l,n,e,d)}function Jn(i,r,e,t){if(i.length===0)return[];let n=i.map((s,l)=>l===0||qr(s,r));return i.length>=2&&n[0]&&n[1]&&e>0&&t*(i[1]-i[0])/e<66&&(n[0]=!1),n}var h={hass:null,traces:new Map,devices:{rows:null,loading:!1,error:null},capture:{target:null,newName:"",preview:null,previewKey:null,previewLoading:!1,previewError:null,creating:!1,createError:null,saved:null,resnap:!1},residual:{rangeS:Gn,endMs:null,answer:null},draft:null};function Qn(i,r){return`${i}:${r}`}function Fi(){return{status:"idle",starts:[],runs:new Map,view:"multiples",collapsed:!1,failedKind:null}}function ei(i,r){return h.traces.get(Qn(i,r))??Fi()}function O(i,r,e){h.traces.set(Qn(i,r),e)}var Gi={"information-outline":"M11,9H13V7H11M12,20C7.59,20 4,16.41 4,12C4,7.59 7.59,4 12,4C16.41,4 20,7.59 20,12C20,16.41 16.41,20 12,20M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M11,17H13V11H11V17Z","alert-circle-outline":"M11,15H13V17H11V15M11,7H13V13H11V7M12,2C6.47,2 2,6.5 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4A8,8 0 0,1 20,12A8,8 0 0,1 12,20Z",menu:"M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z","arrow-left":"M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",refresh:"M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z","chevron-left":"M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z","chevron-right":"M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z"},Ct=class extends f{static{this.properties={icon:{type:String}}}static{this.styles=g`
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
  `}render(){let r=this.icon?Gi[this.icon]:void 0;return r?o`<svg viewBox="0 0 24 24" aria-hidden="true"><path d=${r}></path></svg>`:c}};customElements.get("pg-icon")||customElements.define("pg-icon",Ct);var Lt=class extends f{static{this.properties={variant:{type:String,reflect:!0},text:{type:String},actionLabel:{type:String}}}static{this.styles=[b,g`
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
    `}};customElements.get("pg-banner")||customElements.define("pg-banner",Lt);var Rt=class extends f{static{this.properties={variant:{type:String},label:{type:String},ariaLabel:{attribute:"aria-label",type:String},icon:{type:String},disabled:{type:Boolean},type:{type:String}}}static{this.styles=[b,g`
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

      @media (prefers-reduced-motion: reduce) {
        .btn {
          transition: none;
        }
      }
    `]}_onClick(r){this.disabled&&(r.stopImmediatePropagation(),r.preventDefault())}render(){let r=this.variant??"text";return o`
      <button
        class="btn ${r}"
        type=${this.type??"button"}
        aria-label=${this.ariaLabel||c}
        aria-disabled=${this.disabled?"true":c}
        @click=${this._onClick}
      >
        ${this.icon?o`<pg-icon icon=${this.icon}></pg-icon>`:c}
        ${this.label?o`<span class="text">${this.label}</span>`:c}
        <slot></slot>
      </button>
    `}};customElements.get("pg-button")||customElements.define("pg-button",Rt);var Tt=class extends f{static{this.properties={hass:{attribute:!1},narrow:{type:Boolean},showBack:{type:Boolean},refreshLabel:{type:String},backLabel:{type:String}}}static{this.styles=[b,g`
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
    `]}_onMenu(){this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:!0,composed:!0}))}_onRefresh(){this.dispatchEvent(new CustomEvent("pg-refresh",{bubbles:!0,composed:!0}))}_onBack(){this.dispatchEvent(new CustomEvent("pg-back",{bubbles:!0,composed:!0}))}render(){let r=Be(this.hass?.language),e=yn(this.narrow,this.hass?.dockedSidebar);return o`
      <header class="toolbar">
        <div class="leading">
          ${this.showBack?o`<pg-button
                variant="icon"
                icon="arrow-left"
                .ariaLabel=${this.backLabel||a(r,"nav.back")}
                @click=${this._onBack}
              ></pg-button>`:e?o`<pg-button
                  variant="icon"
                  icon="menu"
                  .ariaLabel=${a(r,"nav.menu")}
                  @click=${this._onMenu}
                ></pg-button>`:c}
        </div>
        <h1 class="title">${a(r,"app.title")}</h1>
        <div class="trailing">
          <pg-button
            variant="icon"
            icon="refresh"
            .ariaLabel=${this.refreshLabel||a(r,"nav.refresh")}
            @click=${this._onRefresh}
          ></pg-button>
        </div>
      </header>
    `}};customElements.get("pg-toolbar")||customElements.define("pg-toolbar",Tt);var Dt=class extends f{constructor(){super(...arguments);this._focusActiveOnUpdate=!1}static{this.properties={lang:{type:String},ids:{attribute:!1},active:{type:String},rtl:{type:Boolean}}}static{this.styles=[b,g`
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
    `]}_select(e){this.dispatchEvent(new CustomEvent("pg-tab",{detail:e,bubbles:!0,composed:!0}))}_onKeydown(e,t){let n=wn(t,e.key,this.rtl===!0);n!==t&&(e.preventDefault(),this._focusActiveOnUpdate=!0,this._select(n))}updated(e){this._focusActiveOnUpdate&&e.has("active")&&(this._focusActiveOnUpdate=!1,this._focusActive())}_focusActive(){this.renderRoot.querySelector("button.selected")?.focus()}render(){let e=this.lang??"en",t=this.ids??[];return o`<div class="strip" role="tablist" aria-label=${a(e,"tab.label")}>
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
        >${a(e,`tab.${n}`)}</button>`})}
    </div>`}};customElements.get("pg-tabs")||customElements.define("pg-tabs",Dt);var Pt=class extends f{static{this.properties={label:{type:String},preview:{type:Boolean}}}static{this.styles=[b,g`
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
    `]}render(){return o`
      <span class="chip pg-term ${this.preview?"preview":""}">${this.label}</span>
    `}};customElements.get("pg-chip")||customElements.define("pg-chip",Pt);var At=class extends f{static{this.properties={lang:{type:String},row:{attribute:!1},selected:{type:Boolean}}}static{this.styles=[b,g`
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
    `]}_meta(r){let e=a(r,"common.na"),t=this.row.runs===null?e:A(r,"row.runs",this.row.runs),n;return this.row.status==="capture_preview"?n=this.row.examples===null?e:A(r,"row.examples",this.row.examples):n=this.row.share_train===null?e:a(r,"row.share",{pct:re(r,this.row.share_train)??e}),`${n} · ${t}`}_chips(r){let e=this.row,t=[];if((e.status==="preview"||e.status==="capture_preview")&&t.push(o`<pg-chip preview .label=${a(r,"chip.preview")}></pg-chip>`),e.status==="capture_preview"&&t.push(o`<pg-chip .label=${a(r,"chip.capture")}></pg-chip>`),e.overlaps!==null){let n=e.overlaps.device?a(r,"chip.overlaps",{device:e.overlaps.device}):a(r,"chip.overlaps_unknown");t.push(o`<pg-chip .label=${n}></pg-chip>`)}return e.similar_dismissed&&t.push(o`<pg-chip .label=${a(r,"chip.similar_dismissed")}></pg-chip>`),e.aliases_count>0&&t.push(o`<pg-chip .label=${a(r,"chip.merged",{n:e.aliases_count})}></pg-chip>`),e.plug_session_active&&t.push(o`<pg-chip .label=${a(r,"chip.plug_session")}></pg-chip>`),t}_onClick(){this.dispatchEvent(new CustomEvent("pg-select",{detail:this.row.signature_id,bubbles:!0,composed:!0}))}render(){if(!this.row)return c;let r=this.lang??"en",e=this._chips(r);return o`
      <button
        class="row ${this.selected?"selected":""}"
        type="button"
        aria-current=${this.selected?"true":c}
        @click=${this._onClick}
      >
        <span class="name pg-heading"
          >${this.row.name??a(r,"candidate.unnamed")}</span
        >
        <span class="meta pg-label">${this._meta(r)}</span>
        ${e.length?o`<span class="chips">${e}</span>`:c}
      </button>
    `}};customElements.get("pg-candidate-row")||customElements.define("pg-candidate-row",At);var Mt=class extends f{static{this.properties={lang:{type:String},rows:{attribute:!1},total:{type:Number},truncated:{type:Boolean},selected:{type:String}}}static{this.styles=[b,g`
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
    `]}focusRow(r){let t=Array.from(this.renderRoot.querySelectorAll("pg-candidate-row")).find(s=>s.row?.signature_id===r);if(!t)return;(t.shadowRoot?.querySelector("button")??t).focus()}focusHeading(){this.renderRoot.querySelector(".heading")?.focus()}_onSelect(r){r.stopPropagation(),this.dispatchEvent(new CustomEvent("pg-select",{detail:r.detail,bubbles:!0,composed:!0}))}render(){let r=this.lang??"en",e=this.rows??[];return o`
      <h2 class="heading pg-heading" tabindex="-1">
        ${a(r,"list.heading_count",{n:this.total??e.length})}
      </h2>
      <p class="note pg-label">${a(r,"list.note")}</p>
      <ul class="rows" @pg-select=${this._onSelect}>
        ${e.map(t=>o`<li>
            <pg-candidate-row
              .lang=${r}
              .row=${t}
              .selected=${t.signature_id===this.selected}
            ></pg-candidate-row>
          </li>`)}
      </ul>
      ${this.truncated?o`<p class="truncated pg-label">
            ${a(r,"list.truncated",{shown:e.length,total:this.total})}
          </p>`:c}
    `}};customElements.get("pg-candidate-list")||customElements.define("pg-candidate-list",Mt);function ti(i,r,e){return i==null||!Array.isArray(i.counts)||i.tz!==e?"unavailable":r>0?"table":"none"}function ri(i,r){let e=Math.max(0,Math.floor(i)),t=Math.max(0,Math.floor(r));return e===0||t===0?0:e*3<=t?1:e*3<=t*2?2:3}function ni(i){let r=Math.max(0,Math.floor(i)),e=Math.floor(r/3),t=Math.floor(2*r/3),n=[{level:1,from:1,to:e},{level:2,from:e+1,to:t},{level:3,from:t+1,to:r}],s=[{level:0,from:0,to:0}];for(let l of n)l.from<=l.to&&s.push(l);return s}var Zi=640;function ii(i){return i>=Zi?"weekdays":"hours"}function ai(i){let r=0;for(let e of i?.counts??[])for(let t of e)t>r&&(r=t);return r}function si(i){let r=t=>String(t).padStart(2,"0"),e=(Math.floor(i)%24+24)%24;return[`${r(e)}:00`,`${r((e+1)%24)}:00`]}var zt=[0,1,2,3,4,5,6],qt=Array.from({length:24},(i,r)=>r),Nt=class extends f{constructor(){super(...arguments);this._cw=0;this._observer=null}static{this.properties={lang:{type:String},heat:{attribute:!1},_cw:{state:!0}}}static{this.styles=[b,g`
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
    `]}firstUpdated(){this._observe()}updated(e){e.has("heat")&&this._measure()}disconnectedCallback(){super.disconnectedCallback(),this._observer?.disconnect(),this._observer=null}_observe(){if(typeof ResizeObserver>"u"){this._measure();return}this._observer=new ResizeObserver(e=>{let t=e[0]?.contentRect?.width??this.clientWidth;t!==this._cw&&(this._cw=t)}),this._observer.observe(this),this._measure()}_measure(){let e=this.clientWidth;e>0&&e!==this._cw&&(this._cw=e)}_cell(e,t,n,s,l){let d=ri(s,l),[p,u]=si(n),m=Z(e,[t]),y=a(e,s===1?"heat.cell.one":"heat.cell.other",{day:m,from:p,to:u,n:s});return o`<td
      class="l${d}"
      title=${y}
      aria-label=${y}
    >
      ${s>0?s:c}
    </td>`}_weekdaysTable(e,t,n){return o`
      <table class="by-weekday" aria-label=${a(e,"heat.table_label")}>
        <thead>
          <tr>
            <th class="pg-term corner-head" scope="col">
              <span class="visually-hidden">${a(e,"heat.corner")}</span>
            </th>
            ${qt.map(s=>o`<th class="pg-term" scope="col">
                ${String(s).padStart(2,"0")}
              </th>`)}
          </tr>
        </thead>
        <tbody>
          ${zt.map(s=>o`
              <tr>
                <th class="pg-term rowhead" scope="row">
                  ${Z(e,[s])}
                </th>
                ${qt.map(l=>this._cell(e,s,l,t.counts[s]?.[l]??0,n))}
              </tr>
            `)}
        </tbody>
      </table>
    `}_hoursTable(e,t,n){return o`
      <table class="by-hour" aria-label=${a(e,"heat.table_label")}>
        <thead>
          <tr>
            <th class="pg-term corner-head" scope="col">
              <span class="visually-hidden">${a(e,"heat.corner")}</span>
            </th>
            ${zt.map(s=>o`<th class="pg-term" scope="col">
                ${Z(e,[s])}
              </th>`)}
          </tr>
        </thead>
        <tbody>
          ${qt.map(s=>o`
              <tr>
                <th class="pg-term rowhead" scope="row">
                  ${String(s).padStart(2,"0")}
                </th>
                ${zt.map(l=>this._cell(e,l,s,t.counts[l]?.[s]??0,n))}
              </tr>
            `)}
        </tbody>
      </table>
    `}_rangeText(e){return e.from===e.to?`${e.from}`:`${e.from}–${e.to}`}_legend(e,t){return o`
      <div class="legend pg-label">
        <span>${a(e,"heat.legend")}</span>
        ${ni(t).map(n=>o`<span class="entry">
            <span class="swatch l${n.level}" aria-hidden="true"></span>
            <span>${this._rangeText(n)}</span>
          </span>`)}
      </div>
    `}render(){let e=this.lang??"en",t=this.heat;if(!t||!Array.isArray(t.counts))return c;let n=ai(t),s=ii(this._cw)==="weekdays"?this._weekdaysTable(e,t,n):this._hoursTable(e,t,n);return o`${s}${this._legend(e,n)}`}};customElements.get("pg-heatmap")||customElements.define("pg-heatmap",Nt);var oi=5,Ht=class extends f{constructor(){super(...arguments);this._expanded=!1}static{this.properties={lang:{type:String},tz:{type:String},occurrences:{attribute:!1},nTotal:{type:Number},_expanded:{state:!0}}}static{this.styles=[b,g`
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

      .table {
        font-variant-numeric: tabular-nums;
      }

      .rhead,
      .rrow {
        display: grid;
        grid-template-columns: 1.8fr 1fr 1fr 1fr 1.6fr;
        gap: 8px;
        padding: 8px 0;
        border-bottom: 1px solid var(--pg-divider);
        align-items: center;
        overflow-wrap: anywhere;
      }

      .rhead {
        color: var(--pg-text-2);
      }

      .cell {
        min-width: 0;
      }

      .source-text {
        color: var(--pg-text);
      }

      .more {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .toggle {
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
        }

        .rrow .when {
          grid-column: 1 / -1;
          font-weight: 500;
          color: var(--pg-text);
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
        .label=${a(e,"runs.source.captured_unmatched")}
      ></pg-chip>`:t.captured?o`<pg-chip .label=${a(e,"runs.source.captured")}></pg-chip>`:o`<span class="source-text"
      >${a(e,"runs.source.detected")}</span
    >`}_onToggle(){this._expanded=!this._expanded}willUpdate(e){e.has("occurrences")&&(this._expanded=!1)}render(){let e=this.lang??"en",t=this.occurrences??[],n=this._expanded?t:t.slice(0,oi),s=this.nTotal??t.length,l=a(e,"common.na");return o`
      <h4 class="heading pg-heading">${a(e,"runs.heading")}</h4>
      ${t.length===0?o`<p class="none pg-body">${a(e,"runs.none")}</p>`:o`
            <div class="table" role="table">
              <div class="rhead pg-term" role="row">
                <span class="cell" role="columnheader"
                  >${a(e,"runs.col.when")}</span
                >
                <span class="cell" role="columnheader"
                  >${a(e,"runs.col.duration")}</span
                >
                <span class="cell" role="columnheader"
                  >${a(e,"runs.col.step")}</span
                >
                <span class="cell" role="columnheader"
                  >${a(e,"runs.col.energy")}</span
                >
                <span class="cell" role="columnheader"
                  >${a(e,"runs.col.source")}</span
                >
              </div>
              ${n.map(d=>o`
                  <div class="rrow pg-body" role="row">
                    <span class="cell when" role="cell"
                      >${D(d.start_ms,this.tz,e)??l}</span
                    >
                    <span class="cell dur" role="cell"
                      >${z(d.dur_s)??l}</span
                    >
                    <span class="cell step" role="cell"
                      >${H(d.step_w)??l}</span
                    >
                    <span class="cell energy" role="cell"
                      >${K(e,d.energy_wh)??l}</span
                    >
                    <span class="cell source" role="cell"
                      >${this._source(e,d)}</span
                    >
                  </div>
                `)}
            </div>
            ${t.length>oi?o`<pg-button
                  class="toggle"
                  variant="text"
                  .label=${this._expanded?a(e,"runs.show_less"):a(e,"runs.show_all",{n:t.length})}
                  @click=${this._onToggle}
                ></pg-button>`:c}
            ${s>t.length?o`<p class="more pg-label">
                  ${a(e,"runs.more",{n:s-t.length})}
                </p>`:c}
          `}
    `}};customElements.get("pg-runs-table")||customElements.define("pg-runs-table",Ht);var Bt=class extends f{static{this.properties={lang:{type:String},tz:{type:String},evidence:{attribute:!1},checking:{type:Boolean}}}static{this.styles=[b,g`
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
    `]}get _data(){let r=this.evidence;return r&&r.state==="ready"&&r.data?r.data:null}_onCheck(){this.checking||this.dispatchEvent(new CustomEvent("pg-check",{bubbles:!0,composed:!0}))}_overview(r,e){let t=a(r,"common.na"),n=e?.n_captured??0,s=e?.window?.observed_days,l=e?.window?.n_days;return o`
      <dl class="grid">
        <div>
          <dt class="pg-term">${a(r,"ov.runs")}</dt>
          <dd class="pg-body">${e?.n_runs??t}</dd>
        </div>
        ${n>0?o`<div>
              <dt class="pg-term">${a(r,"ov.captured")}</dt>
              <dd class="pg-body">${n}</dd>
            </div>`:c}
        <div>
          <dt class="pg-term">${a(r,"ov.first")}</dt>
          <dd class="pg-body">
            ${D(e?.first_ms,this.tz,r)??t}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${a(r,"ov.last")}</dt>
          <dd class="pg-body">${D(e?.last_ms,this.tz,r)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${a(r,"ov.observed")}</dt>
          <dd class="pg-body">
            ${s===void 0||l===void 0?t:a(r,"ov.observed_value",{observed:s,days:l})}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${a(r,"ov.tz")}</dt>
          <dd class="pg-body">${e?this.tz:t}</dd>
        </div>
      </dl>
    `}_rhythm(r,e){let t=a(r,"common.na"),n=Sn(e.rhythm??null);if(n.tooFew)return o`<p class="pg-body">
        ${a(r,"rhythm.too_few",{n:e.n_runs??0,min:e.rhythm_min_runs??0})}
      </p>`;let s=e.rhythm,l=n.tod==="rhythm.tod_range"&&s?.tod?a(r,"rhythm.tod_range",{from:ce(s.tod.from_min)??t,to:ce(s.tod.to_min)??t}):a(r,n.tod),d=n.weekdays==="rhythm.weekdays_top"?a(r,"rhythm.weekdays_top",{days:Z(r,s?.weekdays??[])}):a(r,n.weekdays),p=a(r,"rhythm.basis",{n:e.n_runs??0,d:e.window?.observed_days??0});return o`
      <dl class="grid">
        <div>
          <dt class="pg-term">${a(r,"rhythm.freq")}</dt>
          <dd class="pg-body">
            ${a(r,"rhythm.freq_value",{perDay:L(r,s?.runs_per_day,1)??t,perWeek:L(r,s?.runs_per_week,1)??t})}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${a(r,"rhythm.tod")}</dt>
          <dd class="pg-body">${l}</dd>
        </div>
        <div>
          <dt class="pg-term">${a(r,"rhythm.weekdays")}</dt>
          <dd class="pg-body">${d}</dd>
        </div>
        <div>
          <dt class="pg-term">${a(r,"rhythm.gap")}</dt>
          <dd class="pg-body">${Re(s?.gap_median_s)??t}</dd>
        </div>
      </dl>
      <p class="basis pg-label">${p}</p>
    `}_heat(r,e){let t=e.n_runs??0,n=e.heat??null,s=ti(n,t,this.tz);return s==="unavailable"?o`<p class="heat-unavailable pg-body">
        ${a(r,"heat.unavailable")}
      </p>`:s==="none"?o`<p class="heat-none pg-body">${a(r,"heat.none")}</p>`:o`
      <p class="heat-caption pg-label">
        ${A(r,"heat.caption",t,{tz:this.tz})}
      </p>
      <pg-heatmap .lang=${r} .heat=${n}></pg-heatmap>
    `}_profile(r,e){let t=a(r,"common.na"),n=e.profile,s=n?.phase,l=s?`L${String(s).slice(-1).toUpperCase()}`:t;return o`
      <dl class="grid">
        <div>
          <dt class="pg-term">${a(r,"profile.step")}</dt>
          <dd class="pg-body">${H(n?.step_w?.p50)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${a(r,"profile.duration")}</dt>
          <dd class="pg-body">${z(n?.dur_s?.p50)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${a(r,"profile.per_run")}</dt>
          <dd class="pg-body">${K(r,n?.wh_per_run)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${a(r,"profile.per_day")}</dt>
          <dd class="pg-body">${K(r,n?.wh_per_day)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${a(r,"profile.phase")}</dt>
          <dd class="pg-body">${l}</dd>
        </div>
      </dl>
    `}_hintLabel(r,e,t,n){switch(e){case"few_runs":return a(r,"hint.few_runs",{n:t});case"wide_step_spread":return a(r,"hint.wide_step_spread");case"short_coverage":return a(r,"hint.short_coverage",{d:n});default:return a(r,"hint.unknown",{code:e})}}_hints(r,e){let t=e.hints??[];if(t.length===0)return o`<p class="pg-body">${a(r,"hints.none")}</p>`;let n=e.n_runs??0,s=e.window?.observed_days??0;return o`
      <div class="hints">
        ${t.map(l=>o`<pg-chip
            .label=${this._hintLabel(r,l,n,s)}
          ></pg-chip>`)}
      </div>
    `}render(){let r=this.lang??"en",e=this.evidence?.state??"none",t=this._data,n;return e==="pending"?n=o`
        <p class="message pg-body">${a(r,"evidence.pending")}</p>
        <pg-button
          class="check"
          variant="text"
          .label=${a(r,"evidence.pending_action")}
          .disabled=${this.checking}
          @click=${this._onCheck}
        ></pg-button>
      `:e==="failed"?n=o`<p class="message pg-body">${a(r,"evidence.failed")}</p>`:e==="ready"&&t?n=o`
        <div class="sections">
          <section>${this._overview(r,t)}</section>
          <section>
            <pg-runs-table
              .lang=${r}
              .tz=${this.tz}
              .occurrences=${t.occurrences??[]}
              .nTotal=${t.n_total??t.occurrences?.length??0}
            ></pg-runs-table>
          </section>
          <section>
            <h4 class="pg-heading">${a(r,"rhythm.heading")}</h4>
            ${this._rhythm(r,t)}
          </section>
          <section>
            <h4 class="pg-heading">${a(r,"heat.heading")}</h4>
            ${this._heat(r,t)}
          </section>
          <section>
            <h4 class="pg-heading">${a(r,"profile.heading")}</h4>
            ${this._profile(r,t)}
          </section>
          <section>
            <h4 class="pg-heading">${a(r,"hints.heading")}</h4>
            ${this._hints(r,t)}
          </section>
        </div>
      `:n=this._overview(r,null),o`
      <div class="head">
        <h3 class="heading pg-heading">${a(r,"evidence.heading")}</h3>
        <span class="caveat pg-label">${a(r,"evidence.caveat")}</span>
      </div>
      ${n}
    `}};customElements.get("pg-evidence")||customElements.define("pg-evidence",Bt);var Kt=class extends f{static{this.properties={options:{attribute:!1},value:{type:String},ariaLabel:{attribute:"aria-label",type:String},disabled:{type:Boolean},full:{type:Boolean,reflect:!0}}}static{this.styles=[b,g`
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
    </div>`}};customElements.get("pg-segmented")||customElements.define("pg-segmented",Kt);var ji=0,Ut=class extends f{constructor(){super(...arguments);this._w=0;this._ro=null;this._uid=`pg-gap-${ji+=1}`}static{this.properties={mode:{type:String},trace:{attribute:!1},traces:{attribute:!1},spanMs:{type:Number},maxW:{type:Number},fallMs:{attribute:!1},ariaLabel:{type:String},lang:{type:String},height:{type:Number},fromMs:{attribute:!1},toMs:{attribute:!1},ticks:{attribute:!1},riseMs:{attribute:!1},fallMsAbs:{attribute:!1},windowFromMs:{attribute:!1},windowToMs:{attribute:!1},tz:{type:String}}}static{this.styles=[b,g`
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
    `]}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure()))}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null}firstUpdated(){this._observe(),this._measure()}updated(){this._observe(),this._measure()}_observe(){let e=this.renderRoot.querySelector("figure");e&&this._ro&&this._ro.observe(e)}_measure(){let e=this.renderRoot.querySelector("figure"),t=e?Math.round(e.getBoundingClientRect().width):0;t!==this._w&&(this._w=t,this.requestUpdate())}_seriesPath(e,t,n){let s=Te(e).map(l=>l.w===null?null:{x:t(l.t),y:n(l.w)});return ae(s)}_tile(){let e=Math.max(1,this._w),t=this.height??yt,n=this.spanMs>0?this.spanMs:1,s=this.maxW>0?this.maxW:1,l=1,d=t-1,p=y=>y/n*e,u=y=>d-Math.min(1,Math.max(0,y/s))*(d-l),m=this.trace?this._seriesPath(this.trace,p,u):"",v=this.fallMs===null||this.fallMs===void 0?null:p(this.fallMs);return o`
      <figure>
        <svg
          width=${e}
          height=${t}
          viewBox="0 0 ${e} ${t}"
          role="img"
          aria-label=${this.ariaLabel||c}
        >
          ${w`<line class="topline" x1="0" y1=${l} x2=${e} y2=${l} vector-effect="non-scaling-stroke"></line>`}
          ${w`<line class="baseline axis" x1="0" y1=${d} x2=${e} y2=${d} vector-effect="non-scaling-stroke"></line>`}
          ${m?w`<path class="series" d=${m} vector-effect="non-scaling-stroke"></path>`:c}
          ${v!==null?w`<line class="fall" x1=${v} y1=${d} x2=${v} y2=${d-8} vector-effect="non-scaling-stroke"></line>`:c}
        </svg>
      </figure>
    `}_overlay(){let e=this.lang??"en",t=Math.max(1,this._w),n=Kn("overlay",t),s=t>=540?200:176,l=M.left,d=M.top,p=this.spanMs>0?this.spanMs:1,u=this.maxW>0?this.maxW:1,m=t>=540?4:3,v=_=>l+_/p*n.w,y=_=>d+n.h-Math.min(1,Math.max(0,_/u))*n.h,x=ie(u,m),S=Oe(p,n.w),P=(this.traces??[]).filter(_=>_.trace!==null),q=!1,$=[];for(let _ of P)if(_.trace){_.trace.gaps>0&&(q=!0);for(let B of Fe(Te(_.trace),p,n.w))$.push({x:l+B.x,w:B.w})}return o`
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
          ${x.map(_=>w`<line
              class="gridline"
              x1=${l}
              y1=${y(_)}
              x2=${l+n.w}
              y2=${y(_)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${$.map(_=>w`<rect
              x=${_.x}
              y=${d}
              width=${_.w}
              height=${n.h}
              fill=${`url(#${this._uid})`}
            ></rect>`)}
          ${P.map(_=>_.trace?w`<path
                  class="series"
                  d=${this._seriesPath(_.trace,v,y)}
                  vector-effect="non-scaling-stroke"
                ></path>`:c)}
          ${w`<line class="axis" x1=${l} y1=${d} x2=${l} y2=${d+n.h} vector-effect="non-scaling-stroke"></line>`}
          ${w`<line class="axis" x1=${l} y1=${d+n.h} x2=${l+n.w} y2=${d+n.h} vector-effect="non-scaling-stroke"></line>`}
          ${w`<text x=${l-8} y=${d-2} text-anchor="end">${a(e,"chart.unit")}</text>`}
          ${x.map(_=>w`<text x=${l-8} y=${y(_)+4} text-anchor="end"
              >${Math.round(_)}</text
            >`)}
          ${S.ticks.map(_=>w`<g>
              <line
                class="tick"
                x1=${v(_)}
                y1=${d+n.h}
                x2=${v(_)}
                y2=${d+n.h+4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${v(_)} y=${d+n.h+16} text-anchor="middle"
                >${We(_,S.unit,e)}</text
              >
            </g>`)}
        </svg>
        <p class="axis-caption pg-label">${a(e,"traces.axis_x")}</p>
        <p class="legend pg-label">
          ${A(e,"row.runs",P.length)}${q?o` · ${a(e,"chart.gap_legend")}`:c}
        </p>
      </figure>
    `}_absolute(){let e=this.lang??"en",t=this.tz??"UTC",n=Math.max(1,this._w),s=Fn(n),l=n>=540?160:144,d=ne.left,p=ne.top,u=this.fromMs??0,m=this.toMs??0,v=this.maxW>0?this.maxW:1,y=2,x=R=>d+Ze(R,u,m,s.w),S=R=>p+s.h-Math.min(1,Math.max(0,R/v))*s.h,P=ie(v,y),q=this.trace?Ge(this.trace).map(R=>R.w===null?null:{x:x(R.t),y:S(R.w)}):[],$=ae(q),_=p-12,B=this.windowFromMs===null||this.windowFromMs===void 0?null:x(this.windowFromMs),W=this.windowToMs===null||this.windowToMs===void 0?null:x(this.windowToMs),E=this.riseMs===null||this.riseMs===void 0?null:x(this.riseMs),se=this.fallMsAbs===null||this.fallMsAbs===void 0?null:x(this.fallMsAbs);return o`
      <figure>
        <svg
          width=${n}
          height=${l}
          viewBox="0 0 ${n} ${l}"
          role="img"
          aria-label=${this.ariaLabel||c}
        >
          ${P.map(R=>w`<line
              class="gridline"
              x1=${d}
              y1=${S(R)}
              x2=${d+s.w}
              y2=${S(R)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${$?w`<path class="series" d=${$} vector-effect="non-scaling-stroke"></path>`:c}
          ${w`<line class="axis" x1=${d} y1=${p+s.h} x2=${d+s.w} y2=${p+s.h} vector-effect="non-scaling-stroke"></line>`}
          ${P.map(R=>w`<text x=${d-8} y=${S(R)+4} text-anchor="end"
              >${Math.round(R)}</text
            >`)}
          ${(this.ticks??[]).map(R=>{let X=x(R),Pe=Ie(R,t,e);return w`<g>
              <line
                class="tick"
                x1=${X}
                y1=${p+s.h}
                x2=${X}
                y2=${p+s.h+4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${X} y=${p+s.h+16} text-anchor="middle">
                ${T(R,t)?.slice(0,5)??""}
              </text>
              ${Pe?w`<text x=${X} y=${p+s.h+28} text-anchor="middle">${Pe}</text>`:c}
            </g>`})}
          ${_!==null&&B!==null&&W!==null?w`<line class="bracket" x1=${B} y1=${_} x2=${W} y2=${_} vector-effect="non-scaling-stroke"></line>`:c}
          ${E!==null?w`<g>
                <line class="marker" x1=${E} y1=${p} x2=${E} y2=${p+s.h} vector-effect="non-scaling-stroke"></line>
                <text class="marker-caption" x=${E+8} y=${p-6}>${a(e,"result.on")}</text>
              </g>`:c}
          ${se!==null?w`<g>
                <line class="marker" x1=${se} y1=${p} x2=${se} y2=${p+s.h} vector-effect="non-scaling-stroke"></line>
                <text class="marker-caption" x=${se+8} y=${p-20}>${a(e,"result.off")}</text>
              </g>`:c}
        </svg>
      </figure>
    `}render(){return this.mode==="overlay"?this._overlay():this.mode==="absolute"?this._absolute():this._tile()}};customElements.get("pg-trace-chart")||customElements.define("pg-trace-chart",Ut);var li=8,Vt=class extends f{constructor(){super(...arguments);this._seq=0}static{this.properties={lang:{type:String},tz:{type:String},kind:{type:String},id:{type:String},evidence:{attribute:!1},disabled:{type:Boolean}}}static{this.styles=[b,g`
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
        margin: 4px 0 0;
        color: var(--pg-text);
      }

      .tile .cap .meta,
      .tile .cap .gaps {
        color: var(--pg-text-2);
      }

      .placeholder {
        box-sizing: border-box;
        height: 174px;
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
    `]}_occurrences(){let t=this.evidence?.data?.occurrences;return Array.isArray(t)?t:[]}_starts(){let e=[];for(let t of this._occurrences())typeof t.start_ms=="number"&&e.push(t.start_ms);return e}_ready(){return this.evidence!==null&&this.evidence!==void 0&&this.evidence.state==="ready"&&this.evidence.data!==null}get _state(){return ei(this.kind??"candidate",this.id??"")}refresh(){let e=this._state;e.starts.length===0||e.collapsed||this._load("refresh")}_onLoad(){if(this.disabled)return;let e=this._state;if(e.collapsed&&e.runs.size>0){O(this.kind??"candidate",this.id??"",{...e,collapsed:!1}),this.requestUpdate();return}e.status==="loading"||e.status==="loading_more"||this._load("first")}_onMore(){this.disabled||this._state.status==="loading_more"||this._load("more")}_onHide(){O(this.kind??"candidate",this.id??"",{...this._state,collapsed:!0}),this.requestUpdate()}_onView(e){let t=e.detail;O(this.kind??"candidate",this.id??"",{...this._state,view:t==="overlay"?"overlay":"multiples"}),this.requestUpdate()}async _load(e){let t=h.hass,n=this.kind??"candidate",s=this.id??"";if(t===null||!s)return;let l=this._state,d=this._starts(),p;if(e==="first"?p=d.slice(0,li):e==="more"?p=In(d,l.starts.length):p=[...l.starts],p.length===0)return;let u=++this._seq;e==="more"?O(n,s,{...l,status:"loading_more",failedKind:null}):e==="refresh"?O(n,s,{...l,status:"loading",failedKind:null}):O(n,s,{status:"loading",starts:p,runs:new Map,view:l.view,collapsed:!1,failedKind:null}),this.requestUpdate();try{let m=await jr(t,{kind:n,id:s},p);if(u!==this._seq)return;let v=this._state,x=e==="more"||e==="refresh"?new Map(v.runs):new Map;for(let P of m.traces)x.set(P.start_ms,P);let S=e==="more"?[...v.starts,...p]:p;O(n,s,{status:"ready",starts:S,runs:x,view:v.view,collapsed:!1,failedKind:null})}catch{if(u!==this._seq)return;O(n,s,{...this._state,status:"error",failedKind:e})}this.requestUpdate()}_onRetry(){this.disabled||this._load(this._state.failedKind??"first")}_domain(e){let t=0,n=0;for(let s of e){if(!s.trace)continue;let l=Te(s.trace);l.length>0&&(t=Math.max(t,l[l.length-1].t)),s.trace.max_w!==null&&(n=Math.max(n,s.trace.max_w))}return{spanMs:j(t),maxW:j(n)}}_orderedRuns(e){return e.starts.map(t=>e.runs.get(t)).filter(t=>t!==void 0)}_caption(e,t,n){let s=D(t.start_ms,this.tz,e)??a(e,"common.na"),l=z(t.dur_s??n?.dur_s??null)??a(e,"common.na"),d=H(n?.step_w??null)??a(e,"common.na");return{when:s,duration:l,step:d}}_tile(e,t,n,s){let{when:l,duration:d,step:p}=this._caption(e,t,n),u=t.trace?.max_w??null,m=a(e,"traces.tile_label",{when:l,duration:d,step:p,peak:`${u??a(e,"common.na")} W`}),v=t.state==="ok"&&t.trace!==null,y=t.trace!==null&&t.trace.gaps>0,x=t.dur_s??n?.dur_s??null;return o`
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
          ${y?o`<span class="gaps">${a(e,"traces.gaps")}</span>`:c}
          ${v?c:o`<span class="gaps">${a(e,"traces.aged_tile")}</span>`}
        </figcaption>
      </figure>
    `}_header(e){return o`
      <h3 class="pg-heading">${a(e,"traces.heading")}</h3>
      <p class="intro pg-body">${a(e,"traces.intro")}</p>
    `}_loadButton(e,t){return o`<pg-button
      variant="outlined"
      .label=${a(e,"traces.load")}
      .disabled=${t}
      @click=${this._onLoad}
    ></pg-button>`}_initial(e,t){return o`${this._header(e)}
      <div class="actions">${this._loadButton(e,t)}</div>`}_placeholders(){let e=Array.from({length:li},()=>o`<div class="placeholder" aria-hidden="true"></div>`);return o`<div class="grid" aria-busy="true">
      <span class="visually-hidden">${a(this.lang??"en","common.loading")}</span>
      ${e}
    </div>`}_populated(e,t,n,s,l){let d=n.filter(_=>_.state==="ok"&&_.trace!==null),p=n.length>0&&d.length===0,u=this._domain(d),m=t.status==="loading"||t.status==="loading_more",v=a(e,"traces.shown",{shown:n.length,total:l}),y=Vn(l,t.starts.length);if(p)return o`${this._header(e)}
        <p class="note pg-body">${a(e,"traces.aged_all")}</p>
        <div class="actions">
          <pg-button
            variant="text"
            .label=${a(e,"traces.hide")}
            .disabled=${this.disabled===!0}
            @click=${this._onHide}
          ></pg-button>
        </div>`;let x=new Map;for(let _ of s)typeof _.start_ms=="number"&&x.set(_.start_ms,_);let S=[{value:"multiples",label:a(e,"traces.view_multiples")},{value:"overlay",label:a(e,"traces.view_overlay")}],P=a(e,"traces.overlay_label",{n:d.length,peak:u.maxW}),q=a(e,"traces.scale",{x:z(u.spanMs/1e3)??a(e,"common.na"),y:u.maxW}),$=[...d].reverse();return o`${this._header(e)}
      ${t.status==="error"?o`<p class="note pg-body">${a(e,"traces.error")}</p>
            <pg-button
              variant="text"
              .label=${a(e,"error.retry")}
              .disabled=${this.disabled===!0}
              @click=${this._onRetry}
            ></pg-button>`:c}
      <div class="view" aria-busy=${m?"true":c}>
        <pg-segmented
          .options=${S}
          .value=${t.view}
          .ariaLabel=${a(e,"traces.heading")}
          .disabled=${this.disabled===!0}
          @pg-change=${this._onView}
        ></pg-segmented>
      </div>
      <p class="shown pg-label">${v}</p>
      ${t.view==="multiples"?o`<p class="scale pg-label">${q}</p>
            <div class="grid">
              ${n.map(_=>this._tile(e,_,x.get(_.start_ms),u))}
            </div>`:o`<div class="grid">
            <pg-trace-chart
              mode="overlay"
              .traces=${$}
              .spanMs=${u.spanMs}
              .maxW=${u.maxW}
              .lang=${e}
              .ariaLabel=${P}
            ></pg-trace-chart>
          </div>`}
      <div class="actions">
        ${y>0?o`<pg-button
              variant="outlined"
              .label=${t.status==="loading_more"?a(e,"traces.loading_more"):A(e,"traces.more",y)}
              .disabled=${this.disabled===!0||t.status==="loading_more"}
              @click=${this._onMore}
            ></pg-button>`:o`<span class="note pg-label">${A(e,"traces.all",l)}</span>`}
        <pg-button
          variant="text"
          .label=${a(e,"traces.hide")}
          .disabled=${this.disabled===!0}
          @click=${this._onHide}
        ></pg-button>
      </div>`}render(){let e=this.lang??"en",t=this.disabled===!0;if(!this._ready())return o`${this._header(e)}
        <div class="actions">${this._loadButton(e,!0)}</div>
        <p class="note pg-label">${a(e,"traces.need_evidence")}</p>`;let n=this._occurrences(),s=this._starts();if(s.length===0)return o`${this._header(e)}
        <div class="actions">${this._loadButton(e,!0)}</div>
        <p class="note pg-body">${a(e,"traces.none")}</p>`;let l=this._state,d=this._orderedRuns(l);return l.status==="idle"||l.collapsed&&l.runs.size>0?this._initial(e,t):l.status==="loading"&&d.length===0?o`${this._header(e)}${this._placeholders()}`:l.status==="error"&&d.length===0?o`${this._header(e)}
        <p class="note pg-body">${a(e,"traces.error")}</p>
        <pg-button
          variant="text"
          .label=${a(e,"error.retry")}
          .disabled=${t}
          @click=${this._onRetry}
        ></pg-button>`:d.length===0?o`${this._header(e)}
        <div class="actions">${this._loadButton(e,t)}</div>
        <p class="note pg-body">${a(e,"traces.none")}</p>`:this._populated(e,l,d,n,s.length)}};customElements.get("pg-traces")||customElements.define("pg-traces",Vt);var It=class extends f{static{this.properties={lang:{type:String},row:{attribute:!1},evidence:{attribute:!1},tz:{type:String},checking:{type:Boolean},visibleCount:{type:Number},disabled:{type:Boolean}}}static{this.styles=[b,g`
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
    `]}refreshTraces(){this.renderRoot.querySelector("pg-traces")?.refresh?.()}focusAction(r){let e=this.renderRoot.querySelector(`pg-button[data-action="${r}"]`);if(!e)return;(e.shadowRoot?.querySelector("button")??e).focus()}_emitAction(r){this.dispatchEvent(new CustomEvent("pg-action",{detail:r,bubbles:!0,composed:!0}))}_chips(r){let e=this.row,t=[];if((e.status==="preview"||e.status==="capture_preview")&&t.push(o`<pg-chip preview .label=${a(r,"chip.preview")}></pg-chip>`),e.status==="capture_preview"&&t.push(o`<pg-chip .label=${a(r,"chip.capture")}></pg-chip>`),e.overlaps!==null){let n=e.overlaps.device?a(r,"chip.overlaps",{device:e.overlaps.device}):a(r,"chip.overlaps_unknown");t.push(o`<pg-chip .label=${n}></pg-chip>`)}return e.similar_dismissed&&t.push(o`<pg-chip .label=${a(r,"chip.similar_dismissed")}></pg-chip>`),e.aliases_count>0&&t.push(o`<pg-chip .label=${a(r,"chip.merged",{n:e.aliases_count})}></pg-chip>`),e.plug_session_active&&t.push(o`<pg-chip .label=${a(r,"chip.plug_session")}></pg-chip>`),t}_figures(r){let e=a(r,"common.na"),t=this.row;if(t.status==="capture_preview")return t.examples===null?e:A(r,"detail.examples",t.examples);let n=re(r,t.share_train)??e;return t.status==="validated"?a(r,"detail.share_validated",{train:n,val:re(r,t.share_val)??e}):a(r,"detail.share_preview",{train:n})}render(){if(!this.row)return c;let r=this.lang??"en",e=this._chips(r),t=this.row.status!=="validated";return o`
      <div class="cards">
        <section class="card">
          <h2 class="name pg-display">
            ${this.row.name??a(r,"candidate.unnamed")}
          </h2>
          ${e.length?o`<div class="chips">${e}</div>`:c}
          <p class="figures pg-body">${this._figures(r)}</p>
          ${t?o`<p class="preview-note pg-label">
                ${a(r,"detail.preview_note")}
              </p>`:c}
          <div class="actions">
            ${this.row.confirmable?o`<pg-button
                  class="confirm"
                  data-action="confirm"
                  variant="filled"
                  .label=${a(r,"action.confirm")}
                  .disabled=${this.disabled}
                  @click=${()=>this._emitAction("confirm")}
                ></pg-button>`:c}
            <pg-button
              data-action="rename"
              variant="outlined"
              .label=${a(r,"action.rename")}
              .disabled=${this.disabled}
              @click=${()=>this._emitAction("rename")}
            ></pg-button>
            ${En(this.visibleCount??0)?o`<pg-button
                  data-action="merge"
                  variant="outlined"
                  .label=${a(r,"action.merge")}
                  .disabled=${this.disabled}
                  @click=${()=>this._emitAction("merge")}
                ></pg-button>`:c}
            <pg-button
              data-action="compare"
              variant="outlined"
              .label=${a(r,"action.compare")}
              .disabled=${this.disabled}
              @click=${()=>this._emitAction("compare")}
            ></pg-button>
            <pg-button
              data-action="dismiss"
              variant="outlined"
              .label=${a(r,"action.dismiss")}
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
          ></pg-traces>
        </section>
        <section class="card">
          <pg-evidence
            .lang=${r}
            .tz=${this.tz}
            .evidence=${this.evidence}
            .checking=${this.checking}
          ></pg-evidence>
        </section>
      </div>
    `}};customElements.get("pg-candidate-detail")||customElements.define("pg-candidate-detail",It);var Ot=class i extends f{constructor(){super(...arguments);this._chartWidth=0;this._ro=null;this._observed=null;this._bandPatternId=`pg-band-${i._bandSeq+=1}`}static{this.properties={lang:{type:String},tz:{type:String},a:{attribute:!1},b:{attribute:!1},diff:{attribute:!1},stepComparable:{type:Boolean},loading:{type:Boolean},error:{type:String},disabled:{type:Boolean}}}static{this._bandSeq=0}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure()))}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null,this._observed=null}updated(){let e=this.renderRoot.querySelector("figure.chart");e&&this._ro&&e!==this._observed&&(this._ro.disconnect(),this._ro.observe(e),this._observed=e),this._measure()}_measure(){let e=this.renderRoot.querySelector("figure.chart"),t=e?Math.round(e.getBoundingClientRect().width):0;t!==this._chartWidth&&(this._chartWidth=t,this.requestUpdate())}static{this.styles=[b,g`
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
    `]}_emit(e){this.dispatchEvent(new CustomEvent(e,{bubbles:!0,composed:!0}))}_name(e){let t=this.lang??"en";return e?.name??a(t,"candidate.unnamed")}_stateKey(e){return e===null?null:e.state==="none"?"compare.state_none":e.state==="pending"?"compare.state_pending":e.state==="failed"?"compare.state_failed":null}_sideBox(e,t,n){let s=this._name(n),l=this._stateKey(n);return o`
      <div class="side">
        <div class="side-head">
          <span class="badge pg-label" aria-hidden="true">${t}</span>
          <h4 class="side-name pg-heading">${s}</h4>
        </div>
        <div class="chips">
          <pg-chip
            .label=${a(e,n?.kind==="device"?"compare.kind_device":"compare.kind_candidate")}
          ></pg-chip>
          <pg-chip
            .label=${a(e,n?.type==="program"?"kind.program":"kind.switched")}
          ></pg-chip>
        </div>
        ${l?o`<p class="state-line pg-body">
              ${a(e,l,{name:s})}
              ${n?.state==="pending"?o`<pg-button
                    variant="text"
                    .label=${a(e,"evidence.pending_action")}
                    .disabled=${this.disabled}
                    @click=${()=>this._emit("pg-reread")}
                  ></pg-button>`:c}
            </p>`:c}
      </div>
    `}_headerCard(e){return o`
      <section class="card">
        <h3 class="heading pg-heading">${a(e,"compare.heading")}</h3>
        <div class="sides">
          ${this._sideBox(e,"A",this.a)}
          ${this._sideBox(e,"B",this.b)}
        </div>
        <div class="actions">
          <pg-button
            variant="outlined"
            .label=${a(e,"compare.change")}
            .disabled=${this.disabled}
            @click=${()=>this._emit("pg-change")}
          ></pg-button>
          <pg-button
            variant="text"
            .label=${a(e,"compare.close")}
            @click=${()=>this._emit("pg-close")}
          ></pg-button>
        </div>
      </section>
    `}_magnitude(e,t){return t==="step_w"?n=>`${te(n)} W`:t==="dur_s"?n=>z(n):t==="wh_per_run"||t==="wh_per_day"?n=>K(e,n):t==="gap_s"?n=>Re(n):n=>L(e,n,1)}_sideValue(e,t,n){let s=a(e,"common.na");if(n===null)return s;let l=n[t];return l==null?s:t==="step_w"?H(l)??s:t==="dur_s"?z(l)??s:t==="wh_per_run"||t==="wh_per_day"?K(e,l)??s:t==="gap_s"?Re(l)??s:L(e,l,1)??s}_diffValue(e,t){let n=a(e,"common.na");if(t==="step_w"&&!this.stepComparable)return a(e,"compare.not_comparable");let s=this.diff?this.diff[t]:null;return s==null?n:qn(e,s,this._magnitude(e,t))??n}_metrics(){return[{key:"step_w",label:"profile.step"},{key:"dur_s",label:"profile.duration"},{key:"wh_per_run",label:"profile.per_run"},{key:"wh_per_day",label:"profile.per_day"},{key:"runs_per_day",label:"compare.runs_per_day"},{key:"gap_s",label:"rhythm.gap"}]}_pattern(e,t){let n=a(e,"common.na");if(t===null)return{tod:n,weekdays:n};let s=t.tod===null?n:`${ce(t.tod.from_min)??n}–${ce(t.tod.to_min)??n}`,l=t.weekdays.length===0?n:Z(e,t.weekdays);return{tod:s,weekdays:l}}_diffCard(e){return o`
      <section class="card">
        <h3 class="heading pg-heading">${a(e,"compare.diff_heading")}</h3>
        <p class="note pg-label">${a(e,"compare.diff_note")}</p>
        <div role="table">
          <div class="m-row thead pg-term" role="row">
            <span role="columnheader">${a(e,"compare.col_metric")}</span>
            <span role="columnheader">A</span>
            <span role="columnheader">B</span>
            <span role="columnheader">${a(e,"compare.col_diff")}</span>
          </div>
          ${this._metrics().map(t=>{let n=o`
              <div class="m-row" role="row">
                <span class="m-name pg-term" role="rowheader"
                  >${a(e,t.label)}</span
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
                    >${a(e,"compare.col_diff")}</span
                  >${this._diffValue(e,t.key)}</span
                >
              </div>
            `;return t.key==="step_w"&&!this.stepComparable?o`${n}
                <p class="step-note pg-label">
                  ${a(e,"compare.step_note")}
                </p>`:n})}
        </div>
        <h4 class="pattern-heading pg-heading">
          ${a(e,"compare.pattern_heading")}
        </h4>
        <div role="table">
          <div class="p-row phead pg-term" role="row">
            <span role="columnheader">${a(e,"compare.col_metric")}</span>
            <span role="columnheader">A</span>
            <span role="columnheader">B</span>
          </div>
          ${this._patternRow(e,"rhythm.tod","tod")}
          ${this._patternRow(e,"rhythm.weekdays","weekdays")}
        </div>
      </section>
    `}_patternRow(e,t,n){return o`
      <div class="p-row" role="row">
        <span class="m-name pg-term" role="rowheader">${a(e,t)}</span>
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
      ${this._lineSample(t)} ${a(e,d,p)}
      ${s!==null&&s.p10===null?o`<span class="legend-note">${a(e,"compare.no_band")}</span>`:c}
    </span>`}_legend(e){let t=this.a?.trace??null,n=this.b?.trace??null,s=this._hasBand(t)||this._hasBand(n);return o`
      <div class="legend" role="list">
        ${this._legendLine(e,"A",this.a,t)}
        ${this._legendLine(e,"B",this.b,n)}
      </div>
      ${s?o`<div class="legend band-legend" role="list">
            <span class="legend-item pg-label">
              <span class="band-swatch band-swatch-a" aria-hidden="true"></span>
              ${a(e,"compare.band_note")}
            </span>
            <span class="legend-item pg-label">
              <span
                class="band-swatch band-swatch-b"
                aria-hidden="true"
              ></span>
            </span>
          </div>`:c}
    `}_medianPath(e,t,n){let s=e.median.map((l,d)=>l===null?null:{x:t(xt(e,d)),y:n(l)});return ae(s)}_bandD(e,t,n){return Wn(e.p10??[],e.p90??[],s=>t(On(e,s)),n)}_chart(e){let t=this.a?.trace??null,n=this.b?.trace??null,s=Math.max(1,this._chartWidth),l=s>=540?240:200,d=Math.max(1,s-M.left-M.right),p=l-M.top-M.bottom,u=M.left,m=M.top,v=t?kt(t):0,y=n?kt(n):0,x=j(Math.max(v,y,1)*1.1),S=Math.max($t(t?.p90??t?.median??null)??0,$t(n?.p90??n?.median??null)??0,1),P=j(S),q=s>=540?4:3,$=E=>u+E/x*d,_=E=>m+p-Math.min(1,Math.max(0,E/P))*p,B=ie(P,q),W=Oe(x,d);return o`
      <figure class="chart">
        <svg
          width=${s}
          height=${l}
          viewBox="0 0 ${s} ${l}"
          role="img"
          aria-label=${a(e,"compare.chart_label",{a:this._name(this.a),b:this._name(this.b)})}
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
          ${B.map(E=>w`<line
              class="gridline"
              x1=${u}
              y1=${_(E)}
              x2=${u+d}
              y2=${_(E)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${t&&this._hasBand(t)?w`<path class="band-a" d=${this._bandD(t,$,_)}></path>`:c}
          ${n&&this._hasBand(n)?w`<path
                class="band-b"
                fill=${`url(#${this._bandPatternId})`}
                d=${this._bandD(n,$,_)}
              ></path>`:c}
          ${t?w`<path
                class="line-a"
                d=${this._medianPath(t,$,_)}
                vector-effect="non-scaling-stroke"
              ></path>`:c}
          ${n?w`<path
                class="line-b"
                d=${this._medianPath(n,$,_)}
                vector-effect="non-scaling-stroke"
              ></path>`:c}
          <line class="axis" x1=${u} y1=${m} x2=${u} y2=${m+p} vector-effect="non-scaling-stroke"></line>
          <line class="axis" x1=${u} y1=${m+p} x2=${u+d} y2=${m+p} vector-effect="non-scaling-stroke"></line>
          <text x=${u-8} y=${m-6} text-anchor="end">${a(e,"chart.unit")}</text>
          ${B.map(E=>w`<text x=${u-8} y=${_(E)+4} text-anchor="end"
              >${L(e,E,P<10?1:0)}</text
            >`)}
          ${W.ticks.map(E=>w`<g>
              <line
                class="tick"
                x1=${$(E)}
                y1=${m+p}
                x2=${$(E)}
                y2=${m+p+4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${$(E)} y=${m+p+16} text-anchor="middle"
                >${We(E,W.unit,e)}</text
              >
            </g>`)}
        </svg>
        <figcaption>
          <span class="axis-caption pg-label">${a(e,"traces.axis_x")}</span>
          <span class="aligned pg-label">${a(e,"compare.aligned")}</span>
        </figcaption>
      </figure>
    `}_chartCard(e){return this.loading?o`<section class="card">
        <h3 class="heading pg-heading">${a(e,"compare.trace_heading")}</h3>
        <div class="block-chart" aria-hidden="true"></div>
      </section>`:o`
      <section class="card">
        <h3 class="heading pg-heading">${a(e,"compare.trace_heading")}</h3>
        ${this._legend(e)} ${this._chart(e)}
      </section>
    `}_loadingCard3(e){return o`<section class="card" aria-hidden="true">
      <h3 class="heading pg-heading">${a(e,"compare.diff_heading")}</h3>
      <div class="chip-rows">
        ${[0,1,2,3].map(()=>o`<div class="chip-row"></div>`)}
      </div>
    </section>`}_errorCard(e){return o`<section class="card">
      <div class="error-block">
        <p class="pg-body">${a(e,"compare.error")}</p>
        <pg-button
          variant="text"
          .label=${a(e,"error.retry")}
          .disabled=${this.disabled}
          @click=${()=>this._emit("pg-reread")}
        ></pg-button>
      </div>
    </section>`}render(){let e=this.lang??"en";return o`
      <div class="cards" aria-busy=${this.loading?"true":c}>
        ${this.loading?o`<span class="visually-hidden">${a(e,"common.loading")}</span>`:c}
        ${this._headerCard(e)}
        ${this.error!==null?this._errorCard(e):o`${this._chartCard(e)}
              ${this.loading?this._loadingCard3(e):this._diffCard(e)}`}
      </div>
    `}};customElements.get("pg-compare")||customElements.define("pg-compare",Ot);function je(i){return i.unvalidated?"dev.chip.unvalidated":i.via==="plug_session"?"dev.chip.validated_session":i.via==="class_holdout"?"dev.chip.validated_class":"dev.chip.unvalidated"}function di(i){return i.unvalidated===!1&&typeof i.error_pct=="number"?"dev.row.error":"dev.row.no_figure"}var Xi=["match_score_low","edges_refused","validation_error_rising"];function ci(i){return i.detected?{detected:!0,chip:"dev.chip.drift",reasonKey:Xi.includes(i.reason??"")?`drift.reason.${i.reason}`:"drift.reason.unknown",reasonCode:i.reason}:{detected:!1,bodyKey:i.evidence==="sufficient"?"drift.none":"drift.insufficient"}}function pi(i){return`report.state.${i}`}function ui(i){return i!=="none"}var Wt=class extends f{static{this.properties={lang:{type:String},tz:{type:String},drift:{attribute:!1}}}static{this.styles=[b,g`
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
    `]}render(){let r=this.lang??"en",e=a(r,"common.na"),t=ci(this.drift);return o`
      <div class="head">
        <h3 class="heading pg-heading">${a(r,"drift.heading")}</h3>
        ${t.detected?o`<pg-chip .label=${a(r,t.chip)}></pg-chip>`:c}
      </div>
      ${t.detected?o`
            <p class="body pg-body">
              ${t.reasonKey==="drift.reason.unknown"?a(r,t.reasonKey,{code:t.reasonCode??e}):a(r,t.reasonKey)}
            </p>
            ${this.drift.since_ms!==null?o`<p class="since pg-label">
                  ${a(r,"drift.since",{date:zn(this.drift.since_ms,this.tz)??e})}
                </p>`:c}
          `:o`<p class="body pg-body">${a(r,t.bodyKey)}</p>`}
    `}};customElements.get("pg-drift")||customElements.define("pg-drift",Wt);var Ft=class extends f{static{this.properties={lang:{type:String},tz:{type:String},device:{attribute:!1},validation:{attribute:!1},drift:{attribute:!1},evidence:{attribute:!1},checking:{type:Boolean},disabled:{type:Boolean}}}static{this.styles=[b,g`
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
    `]}_pct(r,e){let t=a(r,"common.na"),n=L(r,e,1);return n===null?t:`${n} %`}_emitAction(r){this.dispatchEvent(new CustomEvent("pg-action",{detail:r,bubbles:!0,composed:!0}))}_chips(r){let e=[o`<pg-chip .label=${a(r,je(this.device))}></pg-chip>`];return this.device.drift&&e.push(o`<pg-chip .label=${a(r,"dev.chip.drift")}></pg-chip>`),e.push(o`<pg-chip
        .label=${a(r,this.device.kind==="program"?"kind.program":"kind.switched")}
      ></pg-chip>`),e}_header(r){let e=a(r,"common.na"),t=this._chips(r),n=this.device.unvalidated?o`<p class="figures pg-body">${a(r,"dev.figure.unvalidated")}</p>`:o`<p class="figures pg-body">
          ${a(r,"dev.figure.validated",{pct:L(r,this.device.error_pct,1)??e})}
        </p>`;return o`
      <section class="card">
        <h2 class="name pg-display">
          ${this.device.name??a(r,"candidate.unnamed")}
        </h2>
        <div class="chips">${t}</div>
        ${n}
        <div class="actions">
          <pg-button
            data-action="compare"
            variant="outlined"
            .label=${a(r,"action.compare")}
            .disabled=${this.disabled}
            @click=${()=>this._emitAction("compare")}
          ></pg-button>
        </div>
      </section>
    `}_validatedRow(r,e,t){return o`<div>
      <dt class="pg-term">${e}</dt>
      <dd class="pg-body">${t}</dd>
    </div>`}_validationCard(r){let e=a(r,"common.na");if(this.device.unvalidated)return o`
        <section class="card">
          <div class="head">
            <h3 class="heading pg-heading">${a(r,"dev.val.heading")}</h3>
          </div>
          <h4 class="pg-heading">${a(r,"dev.val.unvalidated_heading")}</h4>
          <p class="body pg-body">${a(r,"dev.val.unvalidated_body")}</p>
          ${typeof this.device.split_pct=="number"?o`<p class="split pg-label">
                ${a(r,"dev.val.split",{pct:L(r,this.device.split_pct,1)??e})}
              </p>`:c}
        </section>
      `;let t=this.validation,n=this.device.via==="plug_session"?a(r,"dev.val.basis.plug_session",{from:D(t.session_from_ms,this.tz,r)??e,to:D(t.session_to_ms,this.tz,r)??e}):a(r,"dev.val.basis.class_holdout",{peers:t.peers??e,class:t.class??e}),s=this.device.via==="class_holdout"?o`
            ${this._validatedRow(r,a(r,"dev.val.nde"),L(r,t.nde,4)??e)}
            ${this._validatedRow(r,a(r,"dev.val.mae"),L(r,t.mae_w,1)===null?e:`${L(r,t.mae_w,1)} W`)}
            ${this._validatedRow(r,a(r,"dev.val.baseline"),L(r,t.baseline_nde,4)??e)}
            ${this._validatedRow(r,a(r,"dev.val.events"),t.n_events===null?e:String(t.n_events))}
            ${this._validatedRow(r,a(r,"dev.val.holdout"),G(t.holdout_start_ms,t.holdout_end_ms,this.tz,r)??e)}
            ${this._validatedRow(r,a(r,"dev.val.cutoff"),D(t.train_cutoff_ms,this.tz,r)??e)}
          `:c;return o`
      <section class="card">
        <div class="head">
          <h3 class="heading pg-heading">${a(r,"dev.val.heading")}</h3>
        </div>
        <dl class="grid">
          ${this._validatedRow(r,a(r,"dev.val.error"),this._pct(r,this.device.error_pct))}
          ${s}
        </dl>
        <p class="basis pg-label">${n}</p>
      </section>
    `}render(){if(!this.device)return c;let r=this.lang??"en";return o`
      <div class="cards">
        ${this._header(r)}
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
          ></pg-traces>
        </section>
        <section class="card">
          <pg-evidence
            .lang=${r}
            .tz=${this.tz}
            .evidence=${this.evidence}
            .checking=${this.checking}
          ></pg-evidence>
        </section>
      </div>
    `}};customElements.get("pg-device-detail")||customElements.define("pg-device-detail",Ft);var Gt=class extends f{static{this.properties={lang:{type:String},row:{attribute:!1},selected:{type:Boolean}}}static{this.styles=[b,g`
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
    `]}_meta(r){if(di(this.row)==="dev.row.error"){let t=L(r,this.row.error_pct,1)??a(r,"common.na");return a(r,"dev.row.error",{pct:t})}return a(r,"dev.row.no_figure")}_chips(r){let e=[o`<pg-chip .label=${a(r,je(this.row))}></pg-chip>`];return this.row.drift&&e.push(o`<pg-chip .label=${a(r,"dev.chip.drift")}></pg-chip>`),e.push(o`<pg-chip
        .label=${a(r,this.row.kind==="program"?"kind.program":"kind.switched")}
      ></pg-chip>`),e}_onClick(){this.dispatchEvent(new CustomEvent("pg-select",{detail:this.row.uuid,bubbles:!0,composed:!0}))}render(){if(!this.row)return c;let r=this.lang??"en";return o`
      <button
        class="row ${this.selected?"selected":""}"
        type="button"
        aria-current=${this.selected?"true":c}
        @click=${this._onClick}
      >
        <span class="name pg-heading"
          >${this.row.name??a(r,"candidate.unnamed")}</span
        >
        <span class="meta pg-label">${this._meta(r)}</span>
        <span class="chips">${this._chips(r)}</span>
      </button>
    `}};customElements.get("pg-device-row")||customElements.define("pg-device-row",Gt);var Zt=class extends f{static{this.properties={lang:{type:String},rows:{attribute:!1},total:{type:Number},selected:{type:String}}}static{this.styles=[b,g`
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
        ${a(r,"dev.heading_count",{n:this.total??e.length})}
      </h2>
      <p class="note pg-label">${a(r,"dev.note")}</p>
      <ul class="rows" @pg-select=${this._onSelect}>
        ${e.map(t=>o`<li>
            <pg-device-row
              .lang=${r}
              .row=${t}
              .selected=${t.uuid===this.selected}
            ></pg-device-row>
          </li>`)}
      </ul>
    `}};customElements.get("pg-device-list")||customElements.define("pg-device-list",Zt);var Yi=["max_device_error_pct","min_events_pass","min_events_figure","min_usable_days","min_covered_holdout_days","class_min_passing","class_max_median_pct","class_max_peer_pct"],jt=class extends f{constructor(){super(...arguments);this._expanded=!1}static{this.properties={lang:{type:String},tz:{type:String},report:{attribute:!1},loading:{type:Boolean},error:{type:String},_expanded:{state:!0}}}static{this.styles=[b,g`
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
    `]}_onToggle(){this._expanded=!this._expanded}_onRetry(){this.dispatchEvent(new CustomEvent("pg-report-retry",{bubbles:!0,composed:!0}))}willUpdate(e){e.has("report")&&(this._expanded=!1)}_na(e){return a(e,"common.na")}_pct(e,t){let n=L(e,t,1);return n===null?this._na(e):`${n} %`}_reason(e,t,n){let l=["no_shadow_set","grid_mismatch","event_types_mismatch","insufficient_data"].includes(t??"")?`report.reason.${t}`:"report.reason.unknown",d={code:t??this._na(e)};return l==="report.reason.insufficient_data"&&(d.min_usable_days=n?.min_usable_days??this._na(e),d.min_covered_holdout_days=n?.min_covered_holdout_days??this._na(e)),a(e,l,d)}_body(e,t){return t.state==="none"?o`<p class="body pg-body">${a(e,"report.none")}</p>`:t.state==="refused"?o`<p class="body pg-body">
        ${a(e,"report.refused",{reason:this._reason(e,t.reason,t.thresholds)})}
      </p>`:t.state==="not_passed"?o`<p class="body pg-body">
        ${a(e,"report.not_passed",{n:t.measured??this._na(e)})}
      </p>`:o`
      <p class="body pg-body">
        ${a(e,"report.passed",{n:t.measured??this._na(e),p:t.passed??this._na(e)})}
      </p>
      <p class="counts pg-label">
        ${a(e,"report.classes_passed",{p:t.classes_passed??0,n:t.classes.length})}
        ·
        ${a(e,"report.sessions_passed",{p:t.sessions_passed??0,n:t.sessions.length})}
      </p>
    `}_classRow(e,t){let n=this._na(e);return o`<div class="rrow pg-body" role="row">
      <span class="cell first" role="cell">${t.class||n}</span>
      <span class="cell" role="cell">${t.peers??n}</span>
      <span class="cell" role="cell">${t.passing??n}</span>
      <span class="cell" role="cell">${this._pct(e,t.median_error_pct)}</span>
      <span class="cell" role="cell">${this._pct(e,t.max_error_pct)}</span>
      <span class="cell" role="cell"
        >${a(e,t.passes?"report.result.pass":"report.result.fail")}</span
      >
    </div>`}_classes(e,t){return t.classes.length===0?o`<p class="none pg-body">${a(e,"report.classes_none")}</p>`:o`
      <div class="table" role="table">
        <div class="rhead pg-term" role="row">
          <span class="cell" role="columnheader">${a(e,"report.col.class")}</span>
          <span class="cell" role="columnheader">${a(e,"report.col.peers")}</span>
          <span class="cell" role="columnheader">${a(e,"report.col.passing")}</span>
          <span class="cell" role="columnheader">${a(e,"report.col.median")}</span>
          <span class="cell" role="columnheader">${a(e,"report.col.max")}</span>
          <span class="cell" role="columnheader">${a(e,"report.col.result")}</span>
        </div>
        ${t.classes.map(n=>this._classRow(e,n))}
      </div>
    `}_sessionReason(e,t){let s=["insufficient_data","model_error"].includes(t)?`report.session_reason.${t}`:"report.session_reason.unknown";return a(e,s,{code:t})}_sessionRow(e,t){let n=this._na(e),s=t.passes?a(e,"report.result.pass"):t.reason?this._sessionReason(e,t.reason):a(e,"report.result.fail");return o`<div class="sess-row pg-body" role="row">
      <span class="cell first" role="cell">${t.name??n}</span>
      <span class="cell" role="cell"
        >${G(t.window_start_ms,t.window_end_ms,this.tz,e)??n}</span
      >
      <span class="cell" role="cell">${this._pct(e,t.error_pct)}</span>
      <span class="cell" role="cell">${s}</span>
    </div>`}_sessions(e,t){return t.sessions.length===0?o`<p class="none pg-body">${a(e,"report.sessions_none")}</p>`:o`
      <div class="table" role="table">
        <div class="sess-head rhead pg-term" role="row">
          <span class="cell" role="columnheader">${a(e,"report.col.device")}</span>
          <span class="cell" role="columnheader">${a(e,"report.col.window")}</span>
          <span class="cell" role="columnheader">${a(e,"report.col.error")}</span>
          <span class="cell" role="columnheader">${a(e,"report.col.result")}</span>
        </div>
        ${t.sessions.map(n=>this._sessionRow(e,n))}
      </div>
    `}_thresholds(e,t){let n=this._na(e),s=t.thresholds??{};return o`<dl class="pairs">
      ${Yi.map(l=>{let d=s[l],p=d==null?n:l.includes("_pct")?this._pct(e,d):`${d}`;return o`<div>
          <dt class="pg-term">${a(e,`report.th.${l}`)}</dt>
          <dd class="pg-body">${p}</dd>
        </div>`})}
    </dl>`}_details(e,t){let n=this._na(e);return t.state==="refused"?o`
        <div class="details">
          <section>
            <h4 class="pg-heading">${a(e,"report.thresholds")}</h4>
            ${this._thresholds(e,t)}
          </section>
          ${t.holdout?o`<section>
                <h4 class="pg-heading">${a(e,"report.holdout")}</h4>
                <p class="pg-body">
                  ${G(t.holdout.start_ms,t.holdout.end_ms,this.tz,e)??n}
                </p>
              </section>`:c}
          ${t.train_cutoff_ms!==null?o`<section>
                <h4 class="pg-heading">${a(e,"report.cutoff")}</h4>
                <p class="pg-body">
                  ${D(t.train_cutoff_ms,this.tz,e)??n}
                </p>
              </section>`:c}
        </div>
      `:o`
      <div class="details">
        <section>
          <h4 class="pg-heading">${a(e,"report.classes")}</h4>
          ${this._classes(e,t)}
        </section>
        <section>
          <h4 class="pg-heading">${a(e,"report.sessions")}</h4>
          ${this._sessions(e,t)}
        </section>
        <section>
          <h4 class="pg-heading">${a(e,"report.thresholds")}</h4>
          ${this._thresholds(e,t)}
        </section>
        <section>
          <h4 class="pg-heading">${a(e,"report.holdout")}</h4>
          <p class="pg-body">
            ${t.holdout?G(t.holdout.start_ms,t.holdout.end_ms,this.tz,e):n}
          </p>
        </section>
        <section>
          <h4 class="pg-heading">${a(e,"report.cutoff")}</h4>
          <p class="pg-body">
            ${t.train_cutoff_ms!==null?D(t.train_cutoff_ms,this.tz,e)??n:n}
          </p>
        </section>
      </div>
    `}render(){let e=this.lang??"en",t;if(this.error!==null)t=o`
        <p class="body pg-body">${a(e,"error.load_body")}</p>
        <pg-button
          variant="text"
          .label=${a(e,"error.retry")}
          @click=${this._onRetry}
        ></pg-button>
      `;else if(this.loading&&this.report===null)t=o`
        <div aria-busy="true">
          <span class="visually-hidden">${a(e,"common.loading")}</span>
          <div class="chip-block" aria-hidden="true"></div>
        </div>
      `;else if(this.report!==null){let n=this.report,s=ui(n.state);t=o`
        <div class="chip-row">
          <pg-chip .label=${a(e,pi(n.state))}></pg-chip>
        </div>
        ${n.generated_ms!==null?o`<p class="run-at pg-label">
              ${a(e,"report.run_at",{when:D(n.generated_ms,this.tz,e)??this._na(e)})}
            </p>`:c}
        ${this._body(e,n)}
        ${s?o`<button
              class="toggle"
              type="button"
              aria-expanded=${this._expanded?"true":"false"}
              aria-controls="report-details"
              @click=${this._onToggle}
            >
              ${a(e,this._expanded?"report.hide":"report.show")}
            </button>`:c}
        ${s&&this._expanded?o`<div id="report-details" aria-busy=${this.loading?"true":c}>
              ${this._details(e,n)}
            </div>`:c}
      `}else t=o`<p class="body pg-body">${a(e,"report.none")}</p>`;return o`
      <section class="card" aria-busy=${this.loading?"true":c}>
        <h3 class="heading pg-heading">${a(e,"report.heading")}</h3>
        ${t}
      </section>
    `}};customElements.get("pg-validation-report")||customElements.define("pg-validation-report",jt);var Xt=class extends f{constructor(){super(...arguments);this._onReportRetry=e=>{e.stopPropagation(),this.dispatchEvent(new CustomEvent("pg-report-retry",{bubbles:!0,composed:!0}))}}static{this.properties={lang:{type:String},tz:{type:String},wide:{type:Boolean},rows:{attribute:!1},loading:{type:Boolean},error:{type:String},selected:{type:String},detail:{attribute:!1},detailLoading:{type:Boolean},detailError:{type:String},report:{attribute:!1},reportLoading:{type:Boolean},reportError:{type:String},compare:{attribute:!1},checking:{type:Boolean},disabled:{type:Boolean}}}static{this.styles=[b,g`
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
      ${t.busy?o`<span class="visually-hidden">${a(e,"common.loading")}</span>`:c}
      <pg-device-list
        .lang=${e}
        .rows=${t.rows}
        .total=${t.rows.length}
        .selected=${this.selected}
      ></pg-device-list>
    </div>`}_renderLoading(e){return o`
      <section class="state" aria-busy="true">
        <span class="visually-hidden">${a(e,"common.loading")}</span>
        <div class="skeleton" aria-hidden="true">
          ${[0,1,2,3].map(()=>o`<div class="skeleton-row"></div>`)}
        </div>
      </section>
    `}_renderError(e){return o`
      <section class="state">
        <h2 class="pg-heading">${a(e,"dev.error_heading")}</h2>
        <p class="state-body pg-body">${a(e,"error.load_body")}</p>
        <pg-button
          variant="text"
          .label=${a(e,"error.retry")}
          @click=${this._onRetry}
        ></pg-button>
      </section>
    `}_renderNotLoaded(e){return o`
      <section class="state">
        <p class="state-body pg-body">${a(e,"error.not_loaded")}</p>
      </section>
    `}_renderForbidden(e){return o`
      <section class="state">
        <h2 class="pg-heading">${a(e,"forbidden.heading")}</h2>
        <p class="state-body pg-body">${a(e,"forbidden.body")}</p>
      </section>
    `}_renderEmpty(e){return o`
      <section class="state">
        <h2 class="pg-heading">${a(e,"dev.empty.heading")}</h2>
        <p class="state-body pg-body">${a(e,"dev.empty.body")}</p>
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
      ></pg-device-detail>`:this.detailLoading?o`
        <div aria-busy="true">
          <span class="visually-hidden">${a(e,"common.loading")}</span>
          <div class="detail-placeholder" aria-hidden="true"></div>
        </div>
      `:this.detailError!==null?o`
        <div class="detail-error">
          <p class="pg-body">${a(e,"error.generic",{code:this.detailError})}</p>
          <pg-button
            variant="text"
            .label=${a(e,"error.retry")}
            @click=${this._onCheck}
          ></pg-button>
        </div>
      `:o`<p class="pg-body">${a(e,"dev.detail_empty")}</p>`}_renderPopulated(e,t){let n=this.compare!==null?this._renderCompare(e):this._renderDetail(e);return this.wide?o`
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
    ></pg-compare>`}render(){let e=this.lang??"en",t=Ue({rows:this.rows,loading:this.loading,error:this.error}),n;switch(t.kind){case"loading":n=this._renderLoading(e);break;case"error":n=this._renderError(e);break;case"not_loaded":n=this._renderNotLoaded(e);break;case"forbidden":n=this._renderForbidden(e);break;case"empty":n=this._renderEmpty(e);break;default:n=this._renderPopulated(e,t);break}return o`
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
    `}};customElements.get("pg-devices-tab")||customElements.define("pg-devices-tab",Xt);var ue=g`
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
`;var Yt=class extends f{static{this.properties={lang:{type:String},targets:{attribute:!1},loading:{type:Boolean},error:{type:String},target:{attribute:!1},name:{type:String},disabled:{type:Boolean},targetGone:{type:Boolean}}}static{this.styles=[b,ue,g`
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
        ${this.loading?a(r,"common.loading"):a(r,"cap.target.choose")}
      </option>
      <option value="new">${a(r,"cap.target.new")}</option>
      ${t.length>0?o`<optgroup label=${a(r,"group.candidates")}>
            ${t.map(l=>o`<option value=${`candidate:${l.id}`}>
                ${l.name??a(r,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:c}
      ${n.length>0?o`<optgroup label=${a(r,"group.devices")}>
            ${n.map(l=>o`<option value=${`device:${l.id}`}>
                ${l.name??a(r,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:c}
    </select>`}render(){let r=this.lang??"en",e=this.target?.kind==="new_device";return o`<section class="card">
      <h3 class="pg-heading">${a(r,"cap.target.heading")}</h3>
      ${this.error!==null?o`<div class="alert" role="alert">
            <span class="pg-body"
              >${a(r,"error.generic",{code:this.error})}</span
            >
            <pg-button
              variant="text"
              .label=${a(r,"error.retry")}
              @click=${this._onRetry}
            ></pg-button>
          </div>`:c}
      <label class="pg-term" for="cap-target">${a(r,"cap.target.field")}</label>
      ${this._renderTargets(r)}
      ${this.targetGone?o`<p class="field-error pg-label" role="alert">
            ${a(r,"cap.err.target")}
          </p>`:c}
      <p class="hint pg-label">${a(r,"cap.target.hint")}</p>
      ${e?o`<div class="field-row name-row">
            <label class="pg-term" for="cap-name"
              >${a(r,"confirm.field")}</label
            >
            <input
              id="cap-name"
              type="text"
              .value=${this.name}
              ?disabled=${this.disabled}
              @input=${this._onName}
            />
          </div>`:c}
    </section>`}};customElements.get("pg-capture-target")||customElements.define("pg-capture-target",Yt);var Jt=class extends f{static{this.properties={lang:{type:String},tz:{type:String},state:{type:String},reasonCode:{type:String},open:{attribute:!1},maxOpenMin:{type:Number},pending:{type:String},disabled:{type:Boolean},canStart:{type:Boolean},errorText:{type:String}}}static{this.styles=[b,g`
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
    `]}_emit(r){this.dispatchEvent(new CustomEvent(r,{bubbles:!0,composed:!0}))}_stateLabel(r){switch(this.state){case"recording":return a(r,"cap.live.state.recording");case"resolving":return a(r,"cap.live.state.resolving");case"done":return a(r,"cap.live.state.done");case"failed":return a(r,"cap.live.state.failed");case"cancelled":return a(r,"cap.live.state.cancelled");case"interrupted":return a(r,"cap.live.state.interrupted");default:return null}}_startButton(r,e){let t=this.pending==="start"?a(r,"cap.start_pending"):e;return o`<pg-button
      variant="filled"
      .label=${t}
      .disabled=${this.disabled||this.pending!==null||!this.canStart}
      @click=${()=>this._emit("pg-start")}
    ></pg-button>`}_renderIdle(r){return o`
      <p class="body pg-body">${a(r,"cap.live.idle")}</p>
      <div class="row">${this._startButton(r,a(r,"cap.start"))}</div>
    `}_renderRecording(r){let e=T(this.open?.started_ms??null,this.tz),t=this.open?.target?.name??a(r,"candidate.unnamed"),n=this.pending==="stop"?a(r,"cap.stop_pending"):a(r,"cap.stop");return o`
      <p class="body pg-body">
        ${a(r,"cap.live.recording",{time:e??a(r,"common.na"),min:this.maxOpenMin})}
      </p>
      <p class="body pg-label">${a(r,"cap.live.target_for",{name:t})}</p>
      <div class="row">
        <pg-button
          variant="filled"
          .label=${n}
          .disabled=${this.disabled||this.pending!==null}
          @click=${()=>this._emit("pg-stop")}
        ></pg-button>
        <pg-button
          variant="text"
          .label=${a(r,"cap.cancel")}
          .disabled=${this.disabled||this.pending!==null}
          @click=${()=>this._emit("pg-cancel")}
        ></pg-button>
      </div>
    `}_renderResolving(r){return o`
      <p class="body pg-body">${a(r,"cap.live.settling")}</p>
      <div class="row">
        <pg-button
          variant="text"
          .label=${a(r,"evidence.pending_action")}
          .disabled=${this.disabled}
          @click=${()=>this._emit("pg-check")}
        ></pg-button>
      </div>
    `}_renderFailed(r){let e=hn(this.reasonCode),t=a(r,e,{code:this.reasonCode??"unknown"});return o`
      <p class="body pg-body">${t}</p>
      <div class="row">${this._startButton(r,a(r,"cap.start"))}</div>
    `}render(){let r=this.lang??"en",e=this.state??"idle",t=this._stateLabel(r),n;return e==="recording"?n=this._renderRecording(r):e==="resolving"?n=this._renderResolving(r):e==="failed"||e==="cancelled"||e==="interrupted"?n=this._renderFailed(r):n=this._renderIdle(r),o`<section class="card">
      <h3 class="pg-heading">${a(r,"cap.live.heading")}</h3>
      ${t!==null?o`<pg-chip .label=${t}></pg-chip>`:c}
      ${n}
      ${this.errorText!==null?o`<p class="alert pg-body" role="alert">${this.errorText}</p>`:c}
      <p class="visually-hidden" role="status"></p>
    </section>`}};customElements.get("pg-live-capture")||customElements.define("pg-live-capture",Jt);var Qt=class extends f{static{this.properties={label:{type:String}}}static{this.styles=[b,g`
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
      <span class="pg-body">${this.label}</span>
    </div>`}};customElements.get("pg-notice")||customElements.define("pg-notice",Qt);var Xe=300,er=class extends f{static{this.properties={lang:{type:String},tz:{type:String},mode:{type:String},view:{attribute:!1},trace:{attribute:!1},traceLoading:{type:Boolean},wide:{type:Boolean},disabled:{type:Boolean},preview:{attribute:!1},previewLoading:{type:Boolean},stale:{type:Boolean},creating:{type:Boolean},createError:{type:String},saved:{attribute:!1},resnap:{type:Boolean},createReady:{type:Boolean}}}static{this.styles=[b,g`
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
    `]}_emit(r){this.dispatchEvent(new CustomEvent(r,{bubbles:!0,composed:!0}))}get _failed(){let r=this.view?.state;return r==="failed"||r==="cancelled"||r==="interrupted"}_stateWord(r){switch(this.view?.state){case"failed":return a(r,"cap.live.state.failed");case"cancelled":return a(r,"cap.live.state.cancelled");case"interrupted":return a(r,"cap.live.state.interrupted");default:return null}}_sentence(r,e,t){if(e==="none"){if(t==="no_off_edge")return a(r,"cap.live.failed.no_off_edge");if(t==="no_edge_pair")return a(r,"cap.live.failed.no_edge_pair")}return a(r,`result.verdict_text.${e}`)}_renderTraceBox(r){if(this._failed||this.view?.rise_ms===null||this.view===null)return c;if(this.traceLoading)return o`<div class="trace-box" aria-busy="true">
        <span class="pg-body">${a(r,"common.loading")}</span>
      </div>`;let e=this.trace;if(e===null||!e.ok||e.state!=="ok"||e.trace===null){let u=e!==null&&e.ok&&e.state==="aged"?"traces.aged_tile":e!==null&&e.ok&&e.state==="error"?"chart.error":"chart.empty";return o`<div class="trace-box">
        <span class="pg-body">${a(r,u)}</span>
      </div>`}let t=this.view.rise_ms,n=this.view.fall_ms,s=t!==null?t-Xe*1e3:null,l=n!==null?n+Xe*1e3:e.trace.start_ms+e.trace.step_ms;if(s===null||l===null||l<=s)return o`<div class="trace-box">
        <span class="pg-body">${a(r,"chart.empty")}</span>
      </div>`;let d=this.wide?662:238,p=xe(s,l,this.tz,gt(d,l-s));return o`<pg-trace-chart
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
      .ariaLabel=${a(r,"result.heading_settled")}
    ></pg-trace-chart>`}_renderPreviewTrace(r){let e=this.preview,t=e?.trace??null;if(e===null||t===null||e.rise_ms===null||e.fall_ms===null)return c;let n=e.rise_ms,s=e.fall_ms,l=n-Xe*1e3,d=s+Xe*1e3,p=this.wide?662:238,u=xe(l,d,this.tz,gt(p,d-l));return o`<pg-trace-chart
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
      .ariaLabel=${a(r,"result.heading_preview")}
    ></pg-trace-chart>`}_renderValues(r,e){let t=a(r,"common.na"),n=T(e.rise_ms,this.tz)??t,s=T(e.fall_ms,this.tz)??t,l=H(e.step_w)??t,d=z(e.dur_s)??t,p=K(r,e.energy_wh)??t;return o`<dl class="values pg-body">
      <dt class="pg-term">${a(r,"result.on")}</dt>
      <dd>${n}</dd>
      <dt class="pg-term">${a(r,"result.off")}</dt>
      <dd>${s}</dd>
      <dt class="pg-term">${a(r,"runs.col.step")}</dt>
      <dd>${l}</dd>
      <dt class="pg-term">${a(r,"runs.col.duration")}</dt>
      <dd>${d}</dd>
      <dt class="pg-term">${a(r,"runs.col.energy")}</dt>
      <dd>${p}</dd>
    </dl>`}_renderSimilar(r,e){return o`<h4 class="pg-heading">${a(r,"result.similar_heading")}</h4>
      ${e.length===0?o`<p class="body pg-body">${a(r,"result.similar_none")}</p>`:e.map(t=>o`<div class="similar-row">
              <span class="pg-body wrap">${t.name??a(r,"candidate.unnamed")}</span>
              <pg-chip
                .label=${t.kind==="device"?a(r,"compare.kind_device"):a(r,"compare.kind_candidate")}
              ></pg-chip>
              <span class="pg-label"
                >${H(t.step_w)??a(r,"common.na")} ·
                ${z(t.dur_s)??a(r,"common.na")}</span
              >
            </div>`)}`}_renderTwin(r,e,t){if(!e||t===null||t===void 0)return c;let n=t.name??a(r,"candidate.unnamed");return o`<div class="body">
      <pg-chip .label=${a(r,"result.twin")}></pg-chip>
      <pg-notice .label=${a(r,"result.twin_text",{name:n})}></pg-notice>
    </div>`}_renderEarlier(r){let e=this.view?.earlier;if(e==null||e.n===null)return o`<p class="body pg-label">${a(r,"result.earlier_unavailable")}</p>`;let t=e.days??0,n=e.n===1?"result.earlier.one":"result.earlier.other";return o`<p class="body pg-label">
      ${a(r,n,{n:e.n,days:t})}
    </p>`}_renderTeaching(r){let e=this.view?.attached_as;return e==="target_gone"?o`<p class="body pg-label">${a(r,"result.target_gone")}</p>`:o`<p class="body pg-label">${a(r,e==="not_teaching"?"result.teaching_no":"result.teaching_yes")}</p>`}_renderActions(r){return o`<div class="actions">
      ${this._failed?c:o`<pg-button
            variant="outlined"
            .label=${a(r,"result.reassign")}
            .disabled=${this.disabled}
            @click=${()=>this._emit("pg-reassign")}
          ></pg-button>`}
      <pg-button
        variant="outlined"
        .label=${a(r,"result.delete")}
        .disabled=${this.disabled}
        @click=${()=>this._emit("pg-delete")}
      ></pg-button>
    </div>`}_renderLive(r){let e=this.view;if(e===null)return o`<section class="card">
        <h3 class="pg-heading">${a(r,"result.heading_settled")}</h3>
        <p class="body pg-body">${a(r,"cap.live.none")}</p>
      </section>`;let n=this._stateWord(r)??a(r,`result.verdict.${e.verdict??"none"}`),s=e.flags;return o`<section class="card">
      <h3 class="pg-heading">${a(r,"result.heading_settled")}</h3>
      <div class="row"><pg-chip .label=${n}></pg-chip></div>
      <p class="body pg-body">${this._sentence(r,e.verdict??"none",e.reason_code)}</p>
      ${!this._failed&&s.length>0?o`<ul class="flags pg-label">
            ${s.map(l=>o`<li>${a(r,`result.flag.${l}`)}</li>`)}
          </ul>`:c}
      ${this._failed?c:o`
            ${this._renderValues(r,e)} ${this._renderTraceBox(r)}
            ${this._renderSimilar(r,e.similar)} ${this._renderTwin(r,e.near_twin,e.twin)}
            ${this._renderEarlier(r)} ${this._renderTeaching(r)}
          `}
      ${this._renderActions(r)}
    </section>`}_renderPreviewLoading(r){return o`<section class="card" aria-busy="true">
      <h3 class="pg-heading" id="pg-preview-heading" tabindex="-1">
        ${a(r,"result.heading_preview")}
      </h3>
      <div class="ph verdict"></div>
      <div class="ph dl"></div>
      <div class="ph chart"></div>
    </section>`}_renderSaved(r){let e=this.saved?.name??a(r,"candidate.unnamed");return o`<section class="card" id="pg-saved" tabindex="-1">
      <h3 class="pg-heading">${a(r,"result.heading_preview")}</h3>
      <p class="body pg-body" role="status" id="pg-saved-msg">
        ${a(r,"result.created",{name:e})}
      </p>
      <div class="actions">
        <pg-button
          variant="text"
          .label=${a(r,"result.open_review")}
          @click=${()=>this._emit("pg-open-review")}
        ></pg-button>
      </div>
    </section>`}_renderPreview(r){if(this.saved!==null)return this._renderSaved(r);let e=this.preview;if(e===null)return this.previewLoading?this._renderPreviewLoading(r):c;let t=e.verdict??"none",n=this.previewLoading||this.creating,s=e.window_start_ms!==null&&e.window_end_ms!==null;return o`<section class="card" aria-busy=${n?"true":c}>
      <h3 class="pg-heading" id="pg-preview-heading" tabindex="-1">
        ${a(r,"result.heading_preview")}
      </h3>
      <div class="row">
        <pg-chip .label=${a(r,`result.verdict.${t}`)}></pg-chip>
        <span class="pg-label">${a(r,"result.nothing_saved")}</span>
        ${this.stale?o`<pg-chip .label=${a(r,"result.stale_chip")}></pg-chip>`:c}
        ${this.resnap?o`<pg-chip .label=${a(r,"result.resnap_chip")}></pg-chip>`:c}
      </div>
      ${this.resnap?o`<p class="body pg-body status" role="status" id="pg-resnap" tabindex="-1">
            ${a(r,"result.resnap")}
          </p>`:c}
      <p class="body pg-body">${this._sentence(r,t,e.reason_code)}</p>
      ${e.flags.length>0?o`<ul class="flags pg-label">
            ${e.flags.map(l=>o`<li>${a(r,`result.flag.${l}`)}</li>`)}
          </ul>`:c}
      ${this._renderValues(r,e)}
      ${s?o`<p class="body pg-label">
            ${a(r,"result.window_echo",{from:T(e.window_start_ms,this.tz)??"",to:T(e.window_end_ms,this.tz)??""})}
          </p>`:c}
      ${this._renderPreviewTrace(r)}
      ${this._renderSimilar(r,e.similar)}
      ${this._renderTwin(r,e.near_twin,e.twin)}
      ${this.createError!==null?o`<p class="alert pg-body" role="alert">${this.createError}</p>`:c}
      ${t==="none"?o`<p class="body pg-label">${a(r,"result.create_none_hint")}</p>`:o`<div class="actions">
            <pg-button
              variant="filled"
              .label=${a(r,this.creating?"result.create_pending":"result.create")}
              .disabled=${!this.createReady}
              @click=${()=>this._emit("pg-create")}
            ></pg-button>
          </div>`}
    </section>`}render(){let r=this.lang??"en";return this.mode==="preview"?this._renderPreview(r):this._renderLive(r)}};customElements.get("pg-capture-result")||customElements.define("pg-capture-result",er);var tr=class extends f{constructor(){super(...arguments);this._plotW=1;this._plotH=1;this._ro=null;this._downX=0;this._downY=0;this._dragging=!1;this._dragToX=0;this._raf=null;this._dragStartX=0;this._handleWhich=null;this._handleGrabDx=0;this._handleStartDraft=null;this._onToggleArm=()=>{this._armed=!this._armed,this._emit("pg-arm",this._armed)};this._onDrawPointerDown=e=>{if(this.disabled||e.pointerType==="touch"&&!this._armed)return;let t=e.currentTarget;t.setPointerCapture(e.pointerId);let n=t.getBoundingClientRect();this._dragging=!0,this._downX=e.clientX-n.left,this._downY=e.clientY-n.top,this._dragStartX=this._downX,this._dragToX=this._downX};this._onDrawPointerMove=e=>{if(!this._dragging)return;let n=e.currentTarget.getBoundingClientRect();this._dragToX=e.clientX-n.left,this._raf===null&&(this._raf=requestAnimationFrame(()=>{this._raf=null,this._paintDrag(this._dragStartX,this._dragToX)}))};this._finishDrag=(e,t)=>{if(!this._dragging)return;this._dragging=!1;let n=e.currentTarget;try{n.releasePointerCapture(e.pointerId)}catch{}if(this._raf!==null&&(cancelAnimationFrame(this._raf),this._raf=null),t){this.requestUpdate();return}e.pointerType;let s=Nr(this._dragStartX,this._dragToX,this._plotW,this._view);if(s===null){this.draft===null&&(this._tooShort=!0),this.requestUpdate();return}this._tooShort=!1,this._armed=!1,this._emit("pg-draft",s)};this._tooShort=!1;this._onDrawPointerUp=e=>{this._finishDrag(e,!1)};this._onDrawPointerCancel=e=>{this._finishDrag(e,!0)};this._onHandleKey=(e,t)=>{if(this.draft===null)return;let n=Kr(t.key,t.shiftKey,e,this.draft,this._view);n!==this.draft&&(t.preventDefault(),this._emit("pg-draft",n))};this._onHandlePointerDown=(e,t)=>{if(this.disabled||this.draft===null)return;let n=e==="start"?this.draft.start.ms:this.draft.end.ms;if(n===null)return;let s=this.renderRoot.querySelector(".overlay");if(s===null)return;let l=s.getBoundingClientRect();this._handleGrabDx=t.clientX-l.left-de(n,this._plotW,this._view),t.currentTarget.setPointerCapture(t.pointerId),this._handleWhich=e,this._handleStartDraft=this.draft};this._onHandlePointerMove=e=>{if(this._handleWhich===null||this.draft===null)return;let t=this.renderRoot.querySelector(".overlay");if(t===null)return;let n=t.getBoundingClientRect(),s=e.clientX-n.left,l=Hr(this.draft,this._handleWhich,s-this._handleGrabDx,this._plotW,this._view);(l.start.ms!==this.draft.start.ms||l.end.ms!==this.draft.end.ms)&&this._emit("pg-draft",l)};this._onHandlePointerUp=e=>{if(this._handleWhich!==null){try{e.currentTarget.releasePointerCapture(e.pointerId)}catch{}this._handleWhich=null,this._handleStartDraft=null}};this._onHandlePointerCancel=e=>{if(this._handleWhich===null)return;try{e.currentTarget.releasePointerCapture(e.pointerId)}catch{}let t=this._handleStartDraft;this._handleWhich=null,this._handleStartDraft=null,t!==null&&this._emit("pg-draft",t)};this._onInputChange=(e,t)=>{let n=this.draft??{start:{ms:null,typed:null},end:{ms:null,typed:null}},s=t.target.value,l=Ur(s,this.tz),d=e==="start"?{start:l,end:n.end}:{start:n.start,end:l},p=Ir(d,this._view);p!==null&&this._emit("pg-pan",p),this._emit("pg-draft",d)};this._onClear=()=>{this._tooShort=!1,this._emit("pg-draft",null)};this._onPreview=()=>{this.previewReason!==null||this.previewPending||this.disabled||this._emit("pg-preview",void 0)};this._onKeyDown=e=>{e.key==="Escape"&&this._armed&&(this._armed=!1,e.stopPropagation())}}static{this.properties={lang:{type:String},tz:{type:String},rangeS:{type:Number},wide:{type:Boolean},viewFrom:{type:Number},viewTo:{type:Number},bufferStartMs:{type:Number},draft:{attribute:!1},swapping:{type:Boolean},disabled:{type:Boolean},previewReason:{type:String},previewPending:{type:Boolean},previewError:{type:String},previewErrorCode:{type:String},_armed:{state:!0}}}static{this.styles=[b,ue,g`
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
    `]}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure())),this.addEventListener("keydown",this._onKeyDown)}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null,this.removeEventListener("keydown",this._onKeyDown),this._raf!==null&&(cancelAnimationFrame(this._raf),this._raf=null)}updated(){let e=this.renderRoot.querySelector(".overlay");e&&this._ro&&this._ro.observe(e),this._measure(),this._paintBand()}_measure(){let e=this.renderRoot.querySelector(".overlay");if(e){let t=e.getBoundingClientRect();t.width>0&&t.height>0&&(this._plotW=t.width,this._plotH=t.height)}}willUpdate(e){e.has("rangeS")&&!this._drawEnabled&&(this._armed=!1)}get _drawEnabled(){return De(this.rangeS)}get _view(){return{from:this.viewFrom,to:this.viewTo}}_emit(e,t){this.dispatchEvent(new CustomEvent(e,{detail:t,bubbles:!0,composed:!0}))}_paintBand(){let e=this.renderRoot.querySelector(".overlay");if(e===null||!this._drawEnabled||this._dragging)return;let t=e.querySelector(".band-fill"),n=e.querySelector(".band-edge.start"),s=e.querySelector(".band-edge.end");if(t===null||n===null||s===null)return;let l=Br(this.draft,this._plotW,this._view),d=l?l.startX:0,p=l?l.endX:0;t.setAttribute("x",String(l?l.x:0)),t.setAttribute("width",String(l?l.w:0)),n.setAttribute("x1",String(d)),n.setAttribute("x2",String(d)),s.setAttribute("x1",String(p)),s.setAttribute("x2",String(p)),e.style.setProperty("--pg-hs-x",`${d}px`),e.style.setProperty("--pg-he-x",`${p}px`)}_paintDrag(e,t){let n=this.renderRoot.querySelector(".overlay");if(n===null)return;let s=Math.max(0,Math.min(this._plotW,e)),l=Math.max(0,Math.min(this._plotW,t)),d=Math.min(s,l),p=Math.abs(l-s),u=n.querySelector(".band-fill"),m=n.querySelector(".band-edge.start"),v=n.querySelector(".band-edge.end");u?.setAttribute("x",String(d)),u?.setAttribute("width",String(p)),m?.setAttribute("x1",String(s)),m?.setAttribute("x2",String(s)),v?.setAttribute("x1",String(l)),v?.setAttribute("x2",String(l))}get _invalidEdges(){let e=this.previewErrorCode;if(e===null)return{start:!1,end:!1};if(e==="ambiguous_local_time"||e==="nonexistent_local_time"){let t=(this.draft?.start.typed??null)!==null,n=(this.draft?.end.typed??null)!==null;if(t!==n)return{start:t,end:n}}return{start:!0,end:!0}}_overlay(){let e=this.draft,t=e?.start.ms??null,n=e?.end.ms??null,s=t===null?null:de(t,this._plotW,this._view),l=n===null?null:de(n,this._plotW,this._view),d=this.swapping;return o`<div
      class="overlay ${this.wide?"wide":"short"}"
      ?hidden=${d}
      aria-hidden=${d?"true":c}
    >
      <svg class="band-svg" preserveAspectRatio="none" aria-hidden="true">
        <rect class="band-fill" x="0" y="0" width="0" height="100%"></rect>
        <line class="band-edge start" x1="0" y1="0" x2="0" y2="100%"></line>
        <line class="band-edge end" x1="0" y1="0" x2="0" y2="100%"></line>
        ${this._armed?w`<rect class="armed-outline" x="0" y="0" width="100%" height="100%"></rect>`:c}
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
            aria-label=${a(this.lang??"en","win.handle_start")}
            aria-valuemin=${this.viewFrom}
            aria-valuemax=${this.viewTo}
            aria-valuenow=${t??this.viewFrom}
            aria-valuetext=${T(t,this.tz)??""}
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
            aria-label=${a(this.lang??"en","win.handle_end")}
            aria-valuemin=${this.viewFrom}
            aria-valuemax=${this.viewTo}
            aria-valuenow=${n??this.viewTo}
            aria-valuetext=${T(n,this.tz)??""}
            @keydown=${p=>this._onHandleKey("end",p)}
            @pointerdown=${p=>this._onHandlePointerDown("end",p)}
            @pointermove=${this._onHandlePointerMove}
            @pointerup=${this._onHandlePointerUp}
            @pointercancel=${this._onHandlePointerCancel}
          >
            <span class="grip"></span>
          </button>`:c}
    </div>`}_status(e){let t=this.draft,n=t===null?null:Vr(t);if(t===null||n===null)return this._tooShort?o`<p class="status pg-label" role="status">
          ${a(e,"win.too_short_drag")}
        </p>`:o`<p class="status pg-label" role="status">
        ${a(e,"win.status_none")}
      </p>`;let s=T(t.start.ms,this.tz)??"",l=T(t.end.ms,this.tz)??"",d=z(n===null?null:n/1e3)??"";return o`<p class="status pg-label wrap" role="status">
        ${a(e,"win.status_set",{from:s,to:l,duration:d})}
      </p>
      <p class="pg-label">${a(e,"win.span",{duration:d})}</p>`}_inputs(e){let t=this.draft,n=t===null?"":t.start.typed??ye(t.start.ms,this.tz)??"",s=t===null?"":t.end.typed??ye(t.end.ms,this.tz)??"",l=this._invalidEdges;return o`<div class="inputs">
      <label class="field-row">
        <span class="pg-label">${a(e,"win.start")}</span>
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
        <span class="pg-label">${a(e,"win.end")}</span>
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
    <p class="field-hint pg-label">${a(e,"win.tz",{tz:this.tz})}</p>`}_actions(e){let t=this.previewReason;return o`${this.previewError!==null?o`<p class="alert pg-body" role="alert">${this.previewError}</p>`:c}
      <div class="row">
        <button
          class="preview"
          type="button"
          aria-disabled=${t!==null?"true":"false"}
          aria-describedby=${t!==null?"pg-preview-reason":c}
          @click=${this._onPreview}
        >
          ${this.previewPending?a(e,"win.preview_pending"):a(e,"win.preview")}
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
          ${this._armed?a(e,"win.disarm"):a(e,"win.arm")}
        </button>
        <pg-button
          variant="text"
          .label=${a(e,"win.clear")}
          .disabled=${this.disabled||this.draft===null}
          @click=${this._onClear}
        ></pg-button>
      </div>
      ${this._armed?o`<p class="pg-label">${a(e,"win.armed_hint")}</p>`:c}
      ${this._status(e)} ${this._inputs(e)} ${this._actions(e)}
    </div>`:o`<div class="controls">
        <p class="pg-body">${a(e,"win.zoom_hint")}</p>
      </div>`}};customElements.get("pg-window-select")||customElements.define("pg-window-select",tr);var hi=[{value:"3600",label:"1 h"},{value:"21600",label:"6 h"},{value:"86400",label:"24 h"},{value:"604800",label:"7 d"}],Ji=10*6e4,Qi=0,rr=class extends f{constructor(){super(...arguments);this._w=0;this._ro=null;this._uid=`pg-resi-gap-${Qi+=1}`;this._onSegment=e=>{let t=Number(e.detail);Number.isFinite(t)&&t!==this.rangeS&&this._emit("pg-range",t)};this._onEarlier=()=>{let e=this.answer;e!==null&&this._emit("pg-page",e.start_ms)};this._onLater=()=>{let e=this.answer;e!==null&&this._emit("pg-page",e.end_ms+this.rangeS*1e3)};this._onRetry=()=>{this._emit("pg-residual-retry",null)};this._onPlotPointerUp=e=>{if(De(this.rangeS))return;let t=this.answer;if(t===null)return;let n=e.clientX-this._downX,s=e.clientY-this._downY;if(!Zn(n,s))return;let l=St(this._w),d=e.currentTarget.getBoundingClientRect(),p=e.clientX-d.left-I.left,u=l.w>0?Math.min(1,Math.max(0,p/l.w)):0,m=t.start_ms+u*(t.end_ms-t.start_ms),v=jn(m,t.buffer_start_ms,Math.max(t.end_ms,Date.now()));this._emit("pg-zoom",v)};this._downX=0;this._downY=0;this._onPlotPointerDown=e=>{this._downX=e.clientX,this._downY=e.clientY}}static{this.properties={lang:{type:String},tz:{type:String},rangeS:{type:Number},answer:{attribute:!1},loading:{type:Boolean},error:{type:String},draft:{attribute:!1},snapped:{attribute:!1},previewReason:{type:String},previewPending:{type:Boolean},previewError:{type:String},previewErrorCode:{type:String}}}static{this.styles=[b,g`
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
    `]}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure()))}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null}firstUpdated(){this._observe(),this._measure()}updated(){this._observe(),this._measure()}_observe(){this._ro&&this._ro.observe(this)}_measure(){let e=Math.round(this.getBoundingClientRect().width);e!==this._w&&(this._w=e,this.requestUpdate())}get _narrow(){return this._w>0&&this._w<540}_emit(e,t){this.dispatchEvent(new CustomEvent(e,{detail:t,bubbles:!0,composed:!0}))}get _hasData(){let e=this.answer?.trace;return e==null?!1:e.w.some(t=>t!==null)}_yOfFactory(e,t,n){let s=I.top;return l=>s+n-(l-e)/(t-e)*n}_chart(){let e=this.lang??"en",t=this.tz??"UTC",n=this.answer;if(n===null)return c;let s=n.trace;if(s===null)return c;let l=Math.max(1,this._w),d=St(l),p=l>=540?240:200,u=I.left,m=I.top,v=n.start_ms,y=n.end_ms,x=Math.max(1,y-v),S=Un(s.min_w??0,s.max_w??1),P=l>=540?4:3,q=C=>u+Ze(C,v,y,d.w),$=this._yOfFactory(S.lo,S.hi,d.h),_=Ge(s),B=_.map(C=>C.w===null?null:{x:q(C.t),y:$(C.w)}),W=ae(B),E=_.map(C=>({t:C.t-v,w:C.w})),se=Fe(E,x,d.w),R=ie(S.hi,P,S.lo),X=Yn(y,this.rangeS,d.w,t),Pe=Jn(X,t,x,d.w),gr=this.rangeS===604800,mi=!De(this.rangeS);return o`
      <figure>
        <svg
          width=${l}
          height=${p}
          viewBox="0 0 ${l} ${p}"
          role="img"
          aria-label=${this._ariaLabel(e)}
          class=${mi?"plot zoom":"plot"}
          @pointerdown=${this._onPlotPointerDown}
          @pointerup=${this._onPlotPointerUp}
        >
          <defs>
            <pattern id=${this._uid} width="4" height="4" patternUnits="userSpaceOnUse">
              <circle cx="1" cy="1" r="0.5" fill="var(--pg-chart-hatch)"></circle>
            </pattern>
          </defs>
          ${R.map(C=>w`<line
              class="gridline"
              x1=${u}
              y1=${$(C)}
              x2=${u+d.w}
              y2=${$(C)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${se.map(C=>w`<rect
              x=${u+C.x}
              y=${m}
              width=${C.w}
              height=${d.h}
              fill=${`url(#${this._uid})`}
            ></rect>`)}
          ${W?w`<path class="series" d=${W} vector-effect="non-scaling-stroke"></path>`:c}
          ${this._snappedLines(v,y,q,m,d.h)}
          ${w`<line class="axis" x1=${u} y1=${$(0)} x2=${u+d.w} y2=${$(0)} vector-effect="non-scaling-stroke"></line>`}
          ${w`<line class="axis" x1=${u} y1=${m} x2=${u} y2=${m+d.h} vector-effect="non-scaling-stroke"></line>`}
          ${w`<text x=${u-8} y=${m-6} text-anchor="end">${a(e,"chart.unit")}</text>`}
          ${R.map(C=>w`<text x=${u-8} y=${$(C)+4} text-anchor="end"
              >${Math.round(C)}</text
            >`)}
          ${X.map((C,fi)=>{let Ae=q(C),Ye=Pe[fi]?Ie(C,t,e):null,vi=gr?Ye??"":T(C,t)?.slice(0,5)??"";return w`<g>
              <line
                class="tick"
                x1=${Ae}
                y1=${$(0)}
                x2=${Ae}
                y2=${$(0)+4}
                stroke="var(--pg-chart-axis)"
                stroke-width="1"
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${Ae} y=${m+d.h+16} text-anchor="middle">${vi}</text>
              ${!gr&&Ye?w`<text x=${Ae} y=${m+d.h+28} text-anchor="middle">${Ye}</text>`:c}
            </g>`})}
        </svg>
        <pg-window-select
          .lang=${e}
          .tz=${t}
          .rangeS=${this.rangeS}
          .wide=${l>=540}
          .viewFrom=${v}
          .viewTo=${y}
          .bufferStartMs=${n.buffer_start_ms}
          .draft=${this.draft}
          .swapping=${this.loading}
          .previewReason=${this.previewReason}
          .previewPending=${this.previewPending}
          .previewError=${this.previewError}
          .previewErrorCode=${this.previewErrorCode}
        ></pg-window-select>
      </figure>
    `}_ariaLabel(e){let t=this.answer;if(t===null)return"";let n=T(t.start_ms,this.tz)??"",s=T(t.end_ms,this.tz)??"",l=t.trace?.min_w??0,d=t.trace?.max_w??0,p=a(e,"chart.residual_summary",{from:n,to:s,min:Math.round(l),max:Math.round(d)}),u=t.trace?.gaps??0;return u===1?p+=" "+a(e,"chart.residual_gaps.one"):u>1&&(p+=" "+a(e,"chart.residual_gaps.other",{n:u})),p}_legend(e){let t=this.answer?.trace?.gaps??0;return o`<div class="legend pg-label">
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
        </svg>${a(e,"chart.residual_name")}</span
      >
      ${t>0?o`<span class="item"
            ><span class="gap-sample"></span>${a(e,"chart.gap_legend")}</span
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
            </svg>${a(e,"win.legend_draft")}</span
          >`:c}
    </div>`}_footer(e){let t=this.answer;if(t===null)return c;let n=T(t.loaded_at_ms,this.tz);return o`<p class="footer pg-label">
      ${a(e,"chart.loaded_at",{time:n??""})} ·
      ${a(e,"win.tz",{tz:this.tz})}
    </p>`}_controls(e){let t=this.answer,n=Date.now(),s=t!==null&&Et(t.start_ms,t.buffer_start_ms),l=t!==null&&Xn(t.end_ms,n),d=t!==null?G(t.start_ms,t.end_ms,this.tz,e)??"":"",p=t!==null&&t.buffer_start_ms!==null&&!Et(t.start_ms,t.buffer_start_ms);return o`
      <div class="controls">
        <pg-segmented
          .options=${hi}
          .value=${String(this.rangeS)}
          .ariaLabel=${a(e,"win.range_label")}
          ?full=${this._narrow}
          @pg-change=${this._onSegment}
        ></pg-segmented>
        <div class="pager">
          <button
            class="page-button"
            type="button"
            aria-label=${a(e,"win.earlier")}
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
            aria-label=${a(e,"win.later")}
            aria-disabled=${l?c:"true"}
            ?disabled=${!l}
            @click=${this._onLater}
          >
            <pg-icon icon="chevron-right"></pg-icon>
          </button>
        </div>
      </div>
      ${p?o`<p class="pg-label" role="status">
            ${a(e,"win.buffer_start",{when:D(t.buffer_start_ms,this.tz,e)??""})}
          </p>`:c}
    `}_staleNotice(e){let t=this.answer;return t===null||t.newest_ms===null||t.loaded_at_ms-t.newest_ms<=Ji?c:o`<pg-notice
      .label=${a(e,"chart.stale_buffer",{when:D(t.newest_ms,this.tz,e)??""})}
    ></pg-notice>`}_snappedLines(e,t,n,s,l){let d=this.snapped;if(d===null)return c;let p=[];for(let u of[d.rise_ms,d.fall_ms])u!==null&&u>=e&&u<=t&&p.push(n(u));return p.length===0?c:p.map(u=>w`<line
          class="snapped"
          x1=${u}
          y1=${s}
          x2=${u}
          y2=${s+l}
          vector-effect="non-scaling-stroke"
        ></line>`)}render(){let e=this.lang??"en",t=this.answer===null&&this.loading,n=`chart-box ${this._w>=540?"tall":"short"}`;return o`<section class="card">
      <h3 class="pg-heading">${a(e,"win.heading")}</h3>
      <p class="intro pg-body">${a(e,"win.intro")}</p>
      ${this._controls(e)} ${this._staleNotice(e)}
      <div aria-busy=${this.loading?"true":c}>
        ${t?o`<div class=${n}>
              <span class="pg-label">${a(e,"common.loading")}</span>
            </div>`:this.error!==null?o`<div class=${n}>
                <span class="pg-body">${a(e,"chart.error")}</span>
              </div>
              <pg-button
                class="retry"
                variant="outlined"
                .label=${a(e,"error.retry")}
                @click=${this._onRetry}
              ></pg-button>`:this._hasData?o`${this._chart()} ${this._legend(e)}`:o`<div class=${n}>
                  <span class="pg-body">${a(e,"chart.empty")}</span>
                </div>`}
      </div>
      ${this.loading&&this.answer!==null?o`<p class="pg-label" role="status">
            ${a(e,"win.loading_range",{range:hi.find(s=>Number(s.value)===this.rangeS)?.label??""})}
          </p>`:c}
      ${this._footer(e)}
    </section>`}};customElements.get("pg-residual-chart")||customElements.define("pg-residual-chart",rr);var nr=class extends f{static{this.properties={lang:{type:String},tz:{type:String},wide:{type:Boolean},targets:{attribute:!1},targetsLoading:{type:Boolean},targetsError:{type:String},open:{attribute:!1},latest:{attribute:!1},trace:{attribute:!1},traceLoading:{type:Boolean},state:{type:String},reasonCode:{type:String},maxOpenMin:{type:Number},target:{attribute:!1},name:{type:String},targetGone:{type:Boolean},pending:{type:String},canStart:{type:Boolean},errorText:{type:String},disabled:{type:Boolean},rangeS:{type:Number},residual:{attribute:!1},residualLoading:{type:Boolean},residualError:{type:String},draft:{attribute:!1},preview:{attribute:!1},previewLoading:{type:Boolean},previewError:{type:String},previewErrorCode:{type:String},previewReason:{type:String},stale:{type:Boolean},creating:{type:Boolean},createError:{type:String},saved:{attribute:!1},resnap:{type:Boolean},createReady:{type:Boolean}}}static{this.styles=[b,g`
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
    </div>`}};customElements.get("pg-capture-tab")||customElements.define("pg-capture-tab",nr);function ea(){let i=document.activeElement;for(;i?.shadowRoot?.activeElement;)i=i.shadowRoot.activeElement;return i}var k=class extends f{constructor(){super(...arguments);this._opener=null;this._onCancel=e=>{if(!_t(this.pending,"escape")){e.preventDefault();return}this._cancel()};this._onBackdrop=e=>{let t=this._dialogEl;if(t===null||e.target!==t)return;let n=t.getBoundingClientRect();e.clientX>=n.left&&e.clientX<=n.right&&e.clientY>=n.top&&e.clientY<=n.bottom||_t(this.pending,"backdrop")&&this._cancel()}}static{this.properties={lang:{type:String},dialogKind:{type:String},heading:{type:String},pending:{type:Boolean},errorText:{type:String}}}static{this.styles=[b,ue,g`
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
    `]}submitDetail(){return null}submitVariant(){return"filled"}submitDisabled(){return!1}submitVisible(){return!0}cancelLabelKey(){return`${this.dialogKind}.cancel`}get _dialogEl(){return this.renderRoot.querySelector("dialog")}open(){this._opener=ea();let e=this._dialogEl;e&&!e.open&&e.showModal()}close(){this._finish()}submit(){this.pending||this.dispatchEvent(new CustomEvent("pg-submit",{detail:this.submitDetail(),bubbles:!0,composed:!0}))}_finish(){let e=this._dialogEl;e?.open&&e.close(),this._opener?.isConnected&&this._opener.focus()}_cancel(){this.dispatchEvent(new CustomEvent("pg-cancel",{bubbles:!0,composed:!0})),this._finish()}_cancelLabel(){return a(this.lang,this.cancelLabelKey())}submitLabel(){return a(this.lang,kn(this.dialogKind,this.pending))}render(){return o`
      <dialog @cancel=${this._onCancel} @click=${this._onBackdrop}>
        <h2 class="title pg-heading">${this.heading}</h2>
        ${this.renderBody()}
        ${this.errorText?o`<p class="alert pg-body" role="alert">${this.errorText}</p>`:c}
        <div class="footer">
          <pg-button
            variant="text"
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
    `}};var ir=class extends k{open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}submitVariant(){return"filled-danger"}cancelLabelKey(){return"capdel.cancel"}_focusInitial(){if(An!=="cancel")return;this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let r=this.lang??"en";return o`<p class="pg-body">${a(r,"capdel.body")}</p>`}};customElements.get("pg-capture-delete-dialog")||customElements.define("pg-capture-delete-dialog",ir);var ar=class extends k{constructor(){super(...arguments);this._target=null;this._name="";this._serverInvalid=!1;this._onSelect=e=>{let t=e.target.value;if(this._serverInvalid=!1,t==="")this._target=null;else if(t==="new")this._target={kind:"new_device",id:"",name:""};else{let n=t.indexOf(":"),s=t.slice(0,n),l=t.slice(n+1);(s==="candidate"||s==="device")&&(this._target={kind:s,id:l,name:""})}this.requestUpdate()};this._onName=e=>{this._name=e.target.value,this._serverInvalid&&(this._serverInvalid=!1),this.requestUpdate()}}static{this.properties={...k.properties,targets:{attribute:!1},initialTarget:{attribute:!1},initialName:{type:String}}}open(){this._serverInvalid=!1,this._target=this.initialTarget??null,this._name=this.initialName??"",this.requestUpdate(),super.open(),this.updateComplete.then(()=>this._focusSelect())}showNameInvalid(){this._serverInvalid=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusName())}submitDetail(){return{target:this._target,name:this._name}}_value(){let e=this._target;return e===null?"":e.kind==="new_device"?"new":`${e.kind}:${e.id}`}_focusSelect(){this.renderRoot.querySelector("select")?.focus()}_focusName(){let e=this.renderRoot.querySelector("input");e?.focus(),e?.select()}_renderTargets(e){let t=this.targets?.candidates??[],n=this.targets?.devices??[],s=this._value();return o`<select
      id="capre-target"
      .value=${s}
      ?disabled=${this.pending}
      @change=${this._onSelect}
    >
      <option value="" disabled selected=${s===""?"":c}>
        ${a(e,"cap.target.choose")}
      </option>
      <option value="new">${a(e,"cap.target.new")}</option>
      ${t.length>0?o`<optgroup label=${a(e,"group.candidates")}>
            ${t.map(l=>o`<option value=${`candidate:${l.id}`}>
                ${l.name??a(e,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:c}
      ${n.length>0?o`<optgroup label=${a(e,"group.devices")}>
            ${n.map(l=>o`<option value=${`device:${l.id}`}>
                ${l.name??a(e,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:c}
    </select>`}renderBody(){let e=this.lang??"en",t=this._target?.kind==="new_device";return o`
      <p class="pg-body">${a(e,"capre.body")}</p>
      <div class="field-row">
        <label class="pg-term" for="capre-target"
          >${a(e,"cap.target.field")}</label
        >
        ${this._renderTargets(e)}
      </div>
      ${t?o`<div class="field-row">
            <label class="pg-term" for="capre-name"
              >${a(e,"confirm.field")}</label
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
              ${this._serverInvalid?a(e,"name.invalid"):c}
            </span>
          </div>`:c}
    `}};customElements.get("pg-capture-reassign-dialog")||customElements.define("pg-capture-reassign-dialog",ar);var sr=class extends k{constructor(){super(...arguments);this._value="";this._serverInvalid=!1;this._onInput=e=>{this._value=e.target.value,this._serverInvalid&&(this._serverInvalid=!1),this.requestUpdate()};this._onKeydown=e=>{e.key==="Enter"&&(e.preventDefault(),this.submit())}}static{this.properties={...k.properties,initialName:{attribute:!1},firstLabel:{type:String}}}open(){this._serverInvalid=!1,this._value=this.initialName??"",super.open(),this.updateComplete.then(()=>this._focusField())}showNameInvalid(){this._serverInvalid=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusField())}submitDetail(){return{name:this._value}}_focusField(){let e=this.renderRoot.querySelector("input");e&&(e.focus(),e.select())}renderBody(){let e=this.lang??"en",t=this._serverInvalid,n=!t&&Ve(this._value);return o`
      <div class="field-row">
        <label class="pg-label" for="rename-name"
          >${a(e,"rename.field")}</label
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
          ${t||n?a(e,"name.invalid"):c}
        </span>
      </div>
      ${this.firstLabel?o`<p class="pg-label first-seen">
            ${a(e,"rename.first_seen",{label:this.firstLabel})}
          </p>`:c}
    `}};customElements.get("pg-rename-dialog")||customElements.define("pg-rename-dialog",sr);var or=class extends k{constructor(){super(...arguments);this._value="";this._override=!1;this._serverInvalid=!1;this._gateShown=!1;this._onInput=e=>{this._value=e.target.value,this._serverInvalid&&(this._serverInvalid=!1),this.requestUpdate()};this._onOverride=e=>{this._override=e.target.checked};this._onKeydown=e=>{e.key==="Enter"&&(e.preventDefault(),this.submit())}}static{this.properties={...k.properties,initialName:{attribute:!1},status:{type:String},gate:{attribute:!1}}}open(){this._serverInvalid=!1,this._override=!1,this._gateShown=!1,this._value=this.initialName??"",super.open(),this.updateComplete.then(()=>this._focusField())}showNameInvalid(){this._serverInvalid=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusField())}showGate(){this._gateShown=!0,this.requestUpdate()}submitDetail(){return{name:this._value,override:this._override}}_focusField(){let e=this.renderRoot.querySelector("input[type='text']");e&&(e.focus(),e.select())}static{this.styles=[...k.styles,g`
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
    `]}renderBody(){let e=this.lang??"en",t=this.status==="preview"||this.status==="capture_preview",n=this.gate??null,s=n!==null||this._gateShown,l=this._serverInvalid,d=!l&&Ve(this._value);return o`
      <p class="pg-body">${a(e,"confirm.body")}</p>
      ${n?o`<p class="warning pg-body">
            ${a(e,"confirm.warn_gate",{runs:A(e,"runs_captured",n.n),required:n.required})}
          </p>`:t?o`<p class="warning pg-body">${a(e,"confirm.warn_preview")}</p>`:c}
      <div class="field-row">
        <label class="pg-label" for="confirm-name"
          >${a(e,"confirm.field")}</label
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
          ${l||d?a(e,"name.invalid"):c}
        </span>
      </div>
      ${s?o`<label class="anyway-row">
            <input
              type="checkbox"
              .checked=${this._override}
              ?disabled=${this.pending}
              @change=${this._onOverride}
            />
            <span class="pg-body">${a(e,"confirm.anyway")}</span>
          </label>`:c}
    `}};customElements.get("pg-confirm-dialog")||customElements.define("pg-confirm-dialog",or);var lr=class extends k{constructor(){super(...arguments);this._ticked=new Set;this._onTick=e=>{let t=e.target,n=t.value;t.checked?this._ticked.add(n):this._ticked.delete(n),this.requestUpdate()}}static{this.properties={...k.properties,rows:{attribute:!1},targetId:{type:String}}}open(){this._ticked=new Set,super.open(),this.updateComplete.then(()=>this._focusFirst())}submitDetail(){return{sources:this._resolvedSources()}}submitDisabled(){return this._resolvedSources().length===0}_resolvedSources(){return Cn(this.rows??[],[...this._ticked],this.targetId)}_focusFirst(){this.renderRoot.querySelector("input[type='checkbox']")?.focus()}_meta(e,t){let n=a(e,"common.na");if(t.share_train===null||t.share_train===void 0)return n;let s=re(e,t.share_train)??n;return a(e,"row.share",{pct:s})}static{this.styles=[...k.styles,g`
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

      .row input {
        flex: 0 0 auto;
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
    `]}renderBody(){let e=this.lang??"en",t=this.rows??[],n=this._resolvedSources().length===0;return o`
      <p class="pg-body">${a(e,"merge.body")}</p>
      <p class="group-label pg-label" id="merge-field">
        ${a(e,"merge.field")}
      </p>
      <div class="list" role="group" aria-labelledby="merge-field">
        ${t.map(s=>o`<label class="row">
            <input
              type="checkbox"
              .value=${s.signature_id}
              ?checked=${this._ticked.has(s.signature_id)}
              ?disabled=${this.pending}
              @change=${this._onTick}
            />
            <span class="meta-wrap">
              <span class="name pg-body"
                >${s.name??a(e,"candidate.unnamed")}</span
              >
              <span class="meta pg-label">${this._meta(e,s)}</span>
            </span>
          </label>`)}
      </div>
      ${n?o`<p class="helper pg-label">${a(e,"merge.none_selected")}</p>`:c}
    `}};customElements.get("pg-merge-dialog")||customElements.define("pg-merge-dialog",lr);var dr=class extends k{open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}submitVariant(){return"filled-danger"}cancelLabelKey(){return"dismiss.cancel"}_focusInitial(){if(Tn!=="cancel")return;this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let r=this.lang??"en";return o`<p class="pg-body">${a(r,"dismiss.body")}</p>`}};customElements.get("pg-dismiss-dialog")||customElements.define("pg-dismiss-dialog",dr);var cr=class i extends k{constructor(){super(...arguments);this._choice=null;this._group=`compare-pick-${i._seq+=1}`;this._onPick=e=>{let t=e.target,[n,s]=t.value.split("|");this._choice={kind:n,id:s},this.requestUpdate()}}static{this.properties={...k.properties,candidates:{attribute:!1},devices:{attribute:!1},opener:{attribute:!1}}}static{this._seq=0}open(){this._choice=null,super.open(),this.updateComplete.then(()=>this._focusFirst())}submitDetail(){return{choice:this._choice}}submitLabel(){return a(this.lang,"compare.cta")}cancelLabelKey(){return"compare.cancel"}submitDisabled(){return!Rn(this._choice)}submitVisible(){return this._rows().length>0}_rows(){return Ln(this.candidates??[],this.devices??[],this.opener??{kind:"candidate",id:""})}_focusFirst(){this.renderRoot.querySelector("input[type='radio']")?.focus()}_isChosen(e){return this._choice?.kind===e.kind&&this._choice.id===e.id}_meta(e,t){let n=a(e,t.kind==="device"?"compare.kind_device":"compare.kind_candidate"),s=a(e,t.type==="program"?"kind.program":"kind.switched");return`${n} · ${s}`}_group_block(e,t,n){return n.length===0?c:o`
      <p class="group-label pg-label">${a(e,t)}</p>
      ${n.map(s=>o`<label class="row">
          <input
            type="radio"
            class="pick"
            name=${this._group}
            aria-label=${s.name??a(e,"candidate.unnamed")}
            .value=${`${s.kind}|${s.id}`}
            ?checked=${this._isChosen(s)}
            ?disabled=${this.pending}
            @change=${this._onPick}
          />
          <span class="mark" aria-hidden="true"></span>
          <span class="meta-wrap">
            <span class="name pg-body"
              >${s.name??a(e,"candidate.unnamed")}</span
            >
            <span class="meta pg-label">${this._meta(e,s)}</span>
          </span>
        </label>`)}
    `}static{this.styles=[...k.styles,g`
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
    `]}renderBody(){let e=this.lang??"en",t=this._rows();return t.length===0?o`<p class="pg-body">${a(e,"compare.body")}</p>
        <p class="empty pg-body">${a(e,"compare.empty")}</p>`:o`
      <p class="pg-body">${a(e,"compare.body")}</p>
      <div class="list" role="radiogroup" aria-label=${a(e,"compare.body")}>
        ${this._group_block(e,"group.candidates",t.filter(n=>n.kind==="candidate"))}
        ${this._group_block(e,"group.devices",t.filter(n=>n.kind==="device"))}
      </div>
    `}};customElements.get("pg-compare-dialog")||customElements.define("pg-compare-dialog",cr);var pr=5e3,ur=class extends f{constructor(){super(...arguments);this._text=null;this._timer=null;this._remaining=pr;this._startedAt=0;this._hovered=!1;this._focused=!1;this._onMouseEnter=()=>{this._hovered=!0,this._pause()};this._onMouseLeave=()=>{this._hovered=!1,this._resume()};this._onFocusIn=()=>{this._focused=!0,this._pause()};this._onFocusOut=()=>{this._focused=!1,this._resume()}}static{this.styles=[b,g`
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

      .text {
        display: -webkit-box;
        -webkit-line-clamp: 3;
        -webkit-box-orient: vertical;
        overflow: hidden;
      }
    `]}show(e){this._text=e,this._remaining=pr,!this._hovered&&!this._focused&&this._start(),this.requestUpdate()}_start(){this._timer!==null&&clearTimeout(this._timer),this._startedAt=Date.now(),this._timer=setTimeout(()=>this._dismiss(),this._remaining)}_pause(){this._timer!==null&&(clearTimeout(this._timer),this._timer=null,this._remaining=Math.max(0,this._remaining-(Date.now()-this._startedAt)))}_resume(){this._text!==null&&this._timer===null&&!this._hovered&&!this._focused&&this._start()}_dismiss(){this._timer!==null&&(clearTimeout(this._timer),this._timer=null),this._remaining=pr,this._text=null,this.requestUpdate()}disconnectedCallback(){super.disconnectedCallback(),this._timer!==null&&(clearTimeout(this._timer),this._timer=null)}render(){return o`
      <div
        class="live"
        role="status"
        aria-live="polite"
        @mouseenter=${this._onMouseEnter}
        @mouseleave=${this._onMouseLeave}
        @focusin=${this._onFocusIn}
        @focusout=${this._onFocusOut}
      >
        ${this._text!==null?o`<div class="toast" tabindex="0">
              <span class="text pg-body">${this._text}</span>
            </div>`:c}
      </div>
    `}};customElements.get("pg-toast")||customElements.define("pg-toast",ur);var ra=Mr(import.meta.url),gi=840,na={pg:"detail"},hr=class extends f{constructor(){super(...arguments);this._info=null;this._rows=null;this._total=0;this._truncated=!1;this._orphanCount=0;this._loading=!1;this._error=null;this._selected=null;this._wide=!1;this._requested=!1;this._wasConnected=!1;this._observer=null;this._lang="en";this._detail=null;this._detailLoading=!1;this._detailError=null;this._detailRequestedFor=null;this._dialog=null;this._dialogPending=!1;this._dialogError=null;this._dialogTarget=null;this._actionError=null;this._actionPreviousIds=[];this._actionRemovedId="";this._pushedHistory=!1;this._listRequestSeq=0;this._infoRequestSeq=0;this._detailRequestSeq=0;this._tab="review";this._devSelected=null;this._devRequestSeq=0;this._devDetail=null;this._devDetailLoading=!1;this._devDetailError=null;this._devDetailRequestedFor=null;this._devDetailRequestSeq=0;this._devConflict=!1;this._report=null;this._reportLoading=!1;this._reportError=null;this._reportRequestSeq=0;this._compareOpener=null;this._compareA=null;this._compareB=null;this._compareData=null;this._compareLoading=!1;this._compareError=null;this._compareRequestSeq=0;this._capture=null;this._captureLoading=!1;this._captureError=null;this._capturePending=null;this._captureActionError=null;this._captureTargetGone=!1;this._captureRequestSeq=0;this._capturePoll=null;this._captureVisible=!0;this._captureTrace=null;this._captureTraceLoading=!1;this._captureTraceFor=null;this._captureTraceSeq=0;this._captureDialog=null;this._captureDialogPending=!1;this._captureDialogError=null;this._residualLoading=!1;this._residualError=null;this._residualSeq=0;this._previewSeq=0;this._captureConflict=!1;this._previewErrCode=null;this._onPopState=e=>{if(e.state?.pg!=="detail"&&!this._pushedHistory)return;this._pushedHistory=!1,this._compareA!==null&&this._closeCompare();let t=!1;this._devSelected!==null&&(this._clearDeviceDetail(),this._devSelected=null,t=!0),this._selected!==null&&(this._clearDetail(),this._selected=null,t=!0),t&&this.requestUpdate()};this._openCompare=e=>{this._compareOpener=e,this.requestUpdate(),this.updateComplete.then(()=>this._compareDialogEl()?.open())};this._onCompareAction=()=>{if(this._tab==="devices"){let t=this._devDetail?.device;if(!t)return;this._openCompare({kind:"device",id:t.uuid,name:t.name,type:t.kind==="program"?"program":"switched"});return}let e=this._detail?.candidate;e&&this._openCompare({kind:"candidate",id:e.signature_id,name:e.name,type:e.kind==="program"?"program":"switched"})};this._onCompareCancel=()=>{this._compareOpener=null,this.requestUpdate()};this._onCompareSubmit=e=>{let t=e.detail?.choice,n=this._compareOpener,s=this._compareDialogEl();this._compareOpener=null;let l=t?this._pickFor(t):null;if(n===null||l===null){this.requestUpdate(),this.updateComplete.then(()=>s?.close());return}this._compareA=n,this._compareB=l,this._compareData=null,this._compareError=null,this._compareLoading=!0,this.requestUpdate(),this.updateComplete.then(async()=>{s?.close(),await this._loadCompare()})};this._onCompareReread=()=>{this._loadCompare()};this._onCompareChange=()=>{this._compareA!==null&&this._openCompare(this._compareA)};this._onCloseCompare=()=>{this._closeCompare(),this.requestUpdate()};this._onResidualRange=e=>{let t=Number(e.detail);!Number.isFinite(t)||t===h.residual.rangeS||(h.residual={rangeS:t,endMs:null,answer:h.residual.answer},this._loadResidual())};this._onResidualPage=e=>{let t=Number(e.detail);Number.isFinite(t)&&(h.residual={...h.residual,endMs:t>=Date.now()?null:t},this._loadResidual())};this._onResidualZoom=e=>{let t=Number(e.detail);Number.isFinite(t)&&(h.residual={rangeS:21600,endMs:t>=Date.now()?null:t,answer:h.residual.answer},this._loadResidual())};this._onResidualRetry=()=>{this._loadResidual()};this._onDraft=e=>{h.draft=e.detail,this.requestUpdate()};this._onDraftPan=e=>{let t=Number(e.detail);Number.isFinite(t)&&(h.residual={...h.residual,endMs:t>=Date.now()?null:t},this._loadResidual())};this._onPreview=()=>{this._runPreview()};this._onCreate=()=>{this._runCreate()};this._onOpenReview=()=>{this._tab="review",this._loadList(),this.requestUpdate()};this._onVisibility=()=>{this._captureVisible=document.visibilityState!=="hidden",this._captureVisible&&this._tab==="capture"&&this._captureStateValue()==="resolving"&&this._loadCapture()};this._onCaptureTarget=e=>{let t=e.detail;"target"in t&&(h.capture.target=t.target??null,this._captureTargetGone=!1,this._captureActionError=null),"name"in t&&(h.capture.newName=t.name??""),this.requestUpdate()};this._onCaptureStart=()=>{this._captureAction("start")};this._onCaptureStop=()=>{this._captureAction("stop")};this._onCaptureCancel=()=>{this._captureAction("cancel")};this._onCaptureCheck=()=>{this._captureLoading||this._loadCapture()};this._onCaptureDelete=()=>{this._openCaptureDialog("capdel")};this._onCaptureReassign=()=>{this._openCaptureDialog("capre")};this._onCaptureDialogCancel=()=>{this._captureDialog=null,this._captureDialogError=null,this.requestUpdate()};this._onRetryDeviceDetail=()=>{this._devDetailLoading||(this._devDetailError=null,this._devDetailRequestedFor=null,this._ensureDeviceDetail())};this._onReload=()=>{location.reload()};this._onRefresh=()=>{if(this._loadInfo(),this._comparing){this._loadCompare();return}if(this._tab==="devices"){this._devDetailRequestedFor=null,this._loadDevices(),this._loadReport();return}if(this._tab==="capture"){this._captureActionError=null,this._loadCapture(),this._loadResidual();return}this._loadList(!0),this._detailEl()?.refreshTraces()};this._onTab=e=>{let t=e.detail;t!=="review"&&t!=="capture"&&t!=="devices"||t!==this._tab&&(this._pushedHistory&&this._leaveNarrowDetail(),this._comparing&&this._closeCompare(),this._tab=t,t==="devices"?this._ensureDeviceDetail():t==="capture"&&(this._loadCapture(),this._loadResidual()),this.requestUpdate())};this._onDeviceSelect=e=>{let t=e.detail;typeof t!="string"||!t||t===this._devSelected||(this._comparing&&this._closeCompare(),this._devConflict=!1,this._clearDeviceDetail(),this._devSelected=t,this._wide||this._pushDetailHistory(),this._ensureDeviceDetail(),this.requestUpdate())};this._onBannerReload=()=>{if(this._tab==="devices"){this._devConflict=!1,this._devDetailError=null,this._devDetailRequestedFor=null,this._loadDevices();return}if(this._tab==="capture"){this._captureConflict=!1,h.capture={...h.capture,previewError:null,createError:null},this._loadCapture();return}this._onReloadList()};this._onRetryDevices=()=>{this._loadDevices()};this._onRetryReport=()=>{this._loadReport()};this._onSelect=e=>{let t=e.detail;typeof t!="string"||!t||t===this._selected||(this._comparing&&this._closeCompare(),this._clearDetail(),this._selected=t,this._wide||this._pushDetailHistory(),this._ensureDetail(),this.requestUpdate())};this._onBack=()=>{if(this._comparing){this._closeCompare(),this.requestUpdate();return}this._leaveNarrowDetail()};this._onRetryDetail=()=>{this._detailLoading||(this._detailError=null,this._actionError=null,this._detailRequestedFor=null,this._ensureDetail())};this._onReloadList=async()=>{this._detailError=null,this._actionError=null;let e=this._pushedHistory&&!this._wide,t=await this._loadList(!0);if(await this.updateComplete,t!=="ok")return;e&&this._selected===null&&(this._clearDetail(),this.requestUpdate(),history.back());let s=this.renderRoot.querySelector("pg-banner.conflict")?.shadowRoot?.querySelector(".action");if(s){s.focus();return}if(this._selected!==null){this._listEl()?.focusRow(this._selected);return}this._listEl()?.focusHeading()};this._onAction=e=>{let t=e.detail;if(t==="compare"){this._onCompareAction();return}t!=="rename"&&t!=="confirm"&&t!=="merge"&&t!=="dismiss"||(this._dialog=t,this._dialogTarget=this._detail?.candidate??null,this._dialogPending=!1,this._dialogError=null,this.requestUpdate(),this.updateComplete.then(()=>this._dialogEl()?.open()))};this._onDialogCancel=()=>{this._dialog=null,this._dialogTarget=null,this._dialogError=null,this.requestUpdate()};this._onDialogSubmit=async e=>{let t=e.detail,n=this._dialog;if(n===null||this._dialogPending)return;let s=this._dialogTarget;if(!s){let p=this._dialogEl();this._dialog=null,this._dialogTarget=null,this._dialogError=null,this._detailError="conflict",this.requestUpdate(),this.updateComplete.then(()=>p?.close());return}this._dialogPending=!0,this._dialogError=null,this._actionError=null,this._actionPreviousIds=(this._rows??[]).map(p=>p.signature_id),this._actionRemovedId=s.signature_id,this.requestUpdate();let l=null,d;try{n==="rename"?(d=t.name??"",await Qr(this.hass,s,t.name??"")):n==="confirm"?(d=t.name??"",await Jr(this.hass,s,t.name??"",t.override===!0)):n==="merge"?(d=this._detailName(this._lang),await tn(this.hass,s,t.sources??[])):(d=this._detailName(this._lang),await en(this.hass,s))}catch(p){l=N(p),d=""}finally{this._dialogPending=!1}this._applyActionOutcome(l,n,d)}}static{this.properties={hass:{attribute:!1},narrow:{type:Boolean},route:{attribute:!1},panel:{attribute:!1}}}static{this.styles=[b,g`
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
    `]}_setupPanel(){window.addEventListener("popstate",this._onPopState),document.addEventListener("visibilitychange",this._onVisibility);let e=this.renderRoot.querySelector(".body");this._observer||e&&typeof ResizeObserver<"u"&&(this._setWide(e.getBoundingClientRect().width>=gi),this._observer=new ResizeObserver(t=>{let n=t[0]?.contentRect.width??0;this._setWide(n>=gi)}),this._observer.observe(e))}_teardownPanel(){this._observer?.disconnect(),this._observer=null,window.removeEventListener("popstate",this._onPopState),document.removeEventListener("visibilitychange",this._onVisibility),this._stopCapturePoll()}connectedCallback(){super.connectedCallback(),this._setupPanel()}firstUpdated(){this._setupPanel()}updated(){this._setupPanel();let e=this.hass?.themes?.darkMode;if(typeof e=="boolean"){let t=e?"dark":"light";this.style.colorScheme!==t&&(this.style.colorScheme=t)}}disconnectedCallback(){super.disconnectedCallback(),this._teardownPanel()}_clearDetail(){this._detail=null,this._detailLoading=!1,this._detailError=null,this._detailRequestedFor=null,this._pushedHistory=!1}_setWide(e){if(e!==this._wide){if(this._wide=e,e){this._pushedHistory=!1,this._selected===null&&this._rows&&this._rows.length>0&&(this._selected=this._rows[0].signature_id,this._ensureDetail());let t=h.devices.rows;this._devSelected===null&&t&&t.length>0&&(this._devSelected=t[0].uuid,this._ensureDeviceDetail())}else this._clearDetail(),this._selected=null,this._clearDeviceDetail(),this._devSelected=null;this.requestUpdate()}}willUpdate(e){if(e.has("hass")&&this.hass){this._lang=Be(this.hass.language),this.setAttribute("lang",this._lang),h.hass=this.hass;let t=this.hass.connected===!0;this._requested?t&&!this._wasConnected&&(this._loadInfo(),this._loadList(),this._loadDevices(),this._loadReport(),this._loadCapture(),this._loadResidual()):(this._requested=!0,this._loadInfo(),this._loadList(),this._loadDevices(),this._loadReport(),this._loadCapture(),this._loadResidual()),this._wasConnected=t}}async _loadInfo(){let e=++this._infoRequestSeq;try{let t=await Or(this.hass);if(e!==this._infoRequestSeq)return;this._info=t}catch{if(e!==this._infoRequestSeq)return;this._info=null}this.requestUpdate()}async _loadList(e=!1){let t=++this._listRequestSeq;this._loading=!0,this._error=null,this._actionError=null,this.requestUpdate();try{let n=await Xr(this.hass);if(t!==this._listRequestSeq)return"superseded";let s=n.candidates.map(l=>l.signature_id);return this._rows===null?this._selected=vt(s,this._wide):this._selected=bt(this._selected,s,this._wide).select,this._rows=n.candidates,this._total=n.total,this._truncated=n.truncated,this._orphanCount=n.orphan_count,this._selected===null?this._clearDetail():(this._detail!==null&&this._detail.candidate.signature_id!==this._selected&&(this._detail=null,this._detailError=null,this._detailRequestedFor=null),e&&(this._detailRequestedFor=null),this._ensureDetail()),"ok"}catch(n){if(t!==this._listRequestSeq)return"superseded";let s=V(n);return Pn(this._rows!==null)==="action_error_banner"?this._actionError=s:this._error=s,"failed"}finally{t===this._listRequestSeq&&(this._loading=!1,this.requestUpdate())}}_ensureDetail(){let e=this._selected;e===null||this._detailRequestedFor===e||(this._detailRequestedFor=e,this._loadDetail(e))}async _loadDetail(e){let t=++this._detailRequestSeq;this._detailLoading=!0,this._detailError=null,this.requestUpdate();try{let n=await Yr(this.hass,e);if(t!==this._detailRequestSeq)return;this._selected===e&&(this._detail=n,this._actionError=null)}catch(n){if(t!==this._detailRequestSeq)return;if(this._selected===e){let s=N(n);s==="conflict"?this._detailError=s:this._detail!==null?this._actionError=s:this._detailError=s}}finally{t===this._detailRequestSeq&&(this._detailLoading=!1,this.requestUpdate())}}async _loadDevices(){let e=++this._devRequestSeq,t=h.devices.rows!==null;h.devices={rows:h.devices.rows,loading:!0,error:null},this.requestUpdate();try{let n=await Fr(this.hass);if(e!==this._devRequestSeq)return;let s=n.devices.map(d=>d.uuid),l=this._devSelected;t?this._devSelected!==null&&(this._devSelected=bt(this._devSelected,s,this._wide).select):this._devSelected=vt(s,this._wide),h.devices={rows:n.devices,loading:!1,error:null},this._devSelected===null?this._clearDeviceDetail():this._tab==="devices"&&this._ensureDeviceDetail(),t&&l!==null&&l!==this._devSelected&&this.updateComplete.then(()=>this._focusDeviceList())}catch(n){if(e!==this._devRequestSeq)return;h.devices={rows:h.devices.rows,loading:!1,error:V(n)}}this.requestUpdate()}async _loadReport(){let e=++this._reportRequestSeq;this._reportLoading=!0,this._reportError=null,this.requestUpdate();try{let t=await Zr(this.hass);if(e!==this._reportRequestSeq)return;this._report=t}catch(t){if(e!==this._reportRequestSeq)return;this._reportError=V(t)}finally{e===this._reportRequestSeq&&(this._reportLoading=!1,this.requestUpdate())}}_candidatePicks(){return(this._rows??[]).map(e=>({kind:"candidate",id:e.signature_id,name:e.name,type:e.kind==="program"?"program":"switched"}))}_devicePicks(){return(h.devices.rows??[]).map(e=>({kind:"device",id:e.uuid,name:e.name,type:e.kind==="program"?"program":"switched"}))}_pickFor(e){return[...this._candidatePicks(),...this._devicePicks()].find(n=>n.kind===e.kind&&n.id===e.id)??null}_compareDialogEl(){return this.renderRoot.querySelector("pg-compare-dialog")}async _loadCompare(){let e=this._compareA,t=this._compareB;if(e===null||t===null)return;let n=++this._compareRequestSeq;this._compareLoading=!0,this._compareError=null,this.requestUpdate();try{let s=await Wr(this.hass,{kind:e.kind,id:e.id},{kind:t.kind,id:t.id});if(n!==this._compareRequestSeq)return;this._compareData=s}catch(s){if(n!==this._compareRequestSeq)return;let l=N(s);l==="conflict"?(this._closeCompare(),this._tab==="devices"?this._devConflict=!0:this._detailError="conflict"):this._compareError=l}finally{n===this._compareRequestSeq&&(this._compareLoading=!1,this.requestUpdate())}}_closeCompare(){this._compareOpener=null,this._compareA=null,this._compareB=null,this._compareData=null,this._compareLoading=!1,this._compareError=null}_stubSide(e){return{kind:e.kind,id:e.id,name:e.name,type:e.type,state:"",n_runs:null,step_w:null,dur_s:null,wh_per_run:null,wh_per_day:null,runs_per_day:null,gap_s:null,tod:null,weekdays:[],trace:null}}_compareView(){return this._compareA===null||this._compareB===null?null:{a:this._compareData?.a??this._stubSide(this._compareA),b:this._compareData?.b??this._stubSide(this._compareB),diff:this._compareData?.diff??null,stepComparable:this._compareData?.step_comparable??!0,loading:this._compareLoading,error:this._compareError}}get _comparing(){return this._compareA!==null}_captureStateValue(){if(this._capture?.open)return this._capture.open.state;let e=this._capture?.latest;return e&&(e.state==="failed"||e.state==="cancelled"||e.state==="interrupted")?e.state:"idle"}_captureCanStart(){return this._capture?.open==null&&gn(h.capture.target,h.capture.newName)}async _loadCapture(){let e=++this._captureRequestSeq;this._captureLoading=!0,this._captureError=null,this.requestUpdate();try{let t=await rn(this.hass);if(e!==this._captureRequestSeq)return;this._capture=t,this._captureConflict=!1,this._reconcileCaptureTarget(t),this._loadCaptureTrace()}catch(t){if(e!==this._captureRequestSeq)return;this._captureError=V(t)}finally{e===this._captureRequestSeq&&(this._captureLoading=!1,this.requestUpdate(),this._scheduleCapturePoll())}}_reconcileCaptureTarget(e){let t=h.capture.target;if(t===null||t.kind==="new_device"){this._captureTargetGone=!1;return}if((t.kind==="candidate"?e.targets.candidates:e.targets.devices).some(s=>s.id===t.id)){this._captureTargetGone=!1;return}h.capture.target=null,this._captureTargetGone=!0}_loadCaptureTrace(){let e=this._capture?.latest??null;if(!(e!==null&&e.rise_ms!==null&&e.fall_ms!==null)||e===null){this._captureTrace=null,this._captureTraceFor=null,this._captureTraceLoading=!1;return}let n=e.capture_id??"";if(n===""){this._captureTrace=null,this._captureTraceFor=null;return}if(n===this._captureTraceFor)return;this._captureTraceFor=n;let s=++this._captureTraceSeq;this._captureTraceLoading=!0,this.requestUpdate(),on(this.hass,n).then(l=>{s===this._captureTraceSeq&&(this._captureTrace=l)}).catch(()=>{s===this._captureTraceSeq&&(this._captureTrace={ok:!0,state:"error",trace:null},this._captureTraceFor=null)}).finally(()=>{s===this._captureTraceSeq&&(this._captureTraceLoading=!1,this.requestUpdate())})}_scheduleCapturePoll(){this._stopCapturePoll(),mn(this._capture?.open?.state??null,this.hass.connected===!0,this._captureVisible)&&(this._capturePoll=window.setTimeout(()=>{this._capturePoll=null,this._loadCapture()},1e4))}_stopCapturePoll(){this._capturePoll!==null&&(window.clearTimeout(this._capturePoll),this._capturePoll=null)}async _loadResidual(){let e=h.residual,t=++this._residualSeq;this._residualLoading=!0,this._residualError=null,this.requestUpdate();try{let n=await cn(this.hass,e.rangeS,e.endMs??void 0);if(t!==this._residualSeq)return;if(n.state==="error"){this._residualError="unknown";return}h.residual={...e,answer:n}}catch(n){if(t!==this._residualSeq)return;this._residualError=V(n)}finally{t===this._residualSeq&&(this._residualLoading=!1,this.requestUpdate())}}_currentPreviewKey(){return ft(h.draft,h.capture.target)}_previewStale(){return fn(h.capture.previewKey,this._currentPreviewKey())}_previewReasonText(){let e=vn(h.capture.target,h.draft,this.hass.connected===!0);return e===null?null:a(this._lang,e)}_createReady(){return bn(h.capture.preview?.verdict??null,this._previewStale(),h.capture.creating,this.hass.connected===!0,h.capture.target,h.capture.newName)}_captureTargetName(e){return e===null?a(this._lang,"candidate.unnamed"):e.kind==="new_device"?h.capture.newName||a(this._lang,"candidate.unnamed"):(e.kind==="candidate"?this._capture?.targets.candidates:this._capture?.targets.devices)?.find(n=>n.id===e.id)?.name??a(this._lang,"candidate.unnamed")}async _runPreview(){let e=h.capture.target,t=h.draft;if(e===null||t===null||h.capture.previewLoading)return;let n=e.kind==="new_device"?h.capture.newName:e.id,s=++this._previewSeq;h.capture={...h.capture,previewLoading:!0,previewError:null,createError:null,saved:null,resnap:!1},this.requestUpdate();let l=null,d=null;try{l=await pn(this.hass,t,e.kind,n)}catch(u){d=u}if(s!==this._previewSeq)return;if(h.capture={...h.capture,previewLoading:!1},d!==null){if(this._previewErrCode=null,V(d)==="conflict"){this._captureConflict=!0,this._loadCapture(),this.requestUpdate();return}h.capture={...h.capture,previewError:a(this._lang,"error.generic",{code:N(d)})},this.requestUpdate();return}let p=l;if(!p.ok){let u=Ke(p.refused.code);this._previewErrCode=p.refused.code,h.capture={...h.capture,previewError:u!==null?a(this._lang,u,p.refused.details):a(this._lang,"error.generic",{code:p.refused.code})},this.requestUpdate();return}this._previewErrCode=null,h.capture={...h.capture,preview:p.preview,previewKey:ft(t,e),previewError:null,resnap:!1},this.requestUpdate(),await this.updateComplete,this._focusPreviewHeading()}async _runCreate(){let e=h.capture.target,t=h.draft,n=h.capture.preview;if(e===null||t===null||n===null||h.capture.creating)return;let s=e.kind==="new_device"?h.capture.newName:e.id,l=this._captureTargetName(e);h.capture={...h.capture,creating:!0,createError:null},this.requestUpdate();let d=null,p=null;try{d=await un(this.hass,t,e.kind,s,{rise_ms:n.rise_ms,fall_ms:n.fall_ms})}catch(m){p=m}let u=_n(d,p);if(u.kind==="saved"){h.capture={...h.capture,creating:!1,saved:{name:l},preview:null,previewKey:null,createError:null,resnap:!1},this.requestUpdate(),await this.updateComplete,this.renderRoot.querySelector("pg-toast")?.show(a(this._lang,"toast.capture_created",{name:l})),this._loadCapture(),this._focusSaved();return}if(u.kind==="resnap"){h.capture={...h.capture,creating:!1,preview:u.preview,previewKey:this._currentPreviewKey(),resnap:!0,createError:null},this.requestUpdate(),await this.updateComplete,this._focusResnap();return}if(u.kind==="conflict"){h.capture={...h.capture,creating:!1},this._captureConflict=!0,this._loadCapture(),this.requestUpdate();return}h.capture={...h.capture,creating:!1,createError:a(this._lang,u.key,u.params)},this.requestUpdate()}_previewHeadingEl(){return this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot?.querySelectorAll("pg-capture-result")?.[1]?.shadowRoot?.querySelector("#pg-preview-heading")}_focusPreviewHeading(){let e=this._previewHeadingEl();e&&(e.focus(),e.scrollIntoView({block:"nearest"}))}_focusResnap(){this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot?.querySelectorAll("pg-capture-result")?.[1]?.shadowRoot?.querySelector("#pg-resnap")?.focus()}_focusSaved(){this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot?.querySelectorAll("pg-capture-result")?.[1]?.shadowRoot?.querySelector("#pg-saved")?.focus()}async _captureAction(e){if(this._capturePending!==null)return;this._captureActionError=null,this._captureTargetGone=!1,(e==="start"||e==="stop")&&(this._capturePending=e),this.requestUpdate();let t;try{if(e==="start"){let n=h.capture.target;if(n===null)return;let s=n.kind==="new_device"?h.capture.newName:n.id;t=await nn(this.hass,n.kind,s)}else e==="stop"?t=await an(this.hass,this._capture?.open?.capture_id):t=await sn(this.hass,this._capture?.open?.capture_id)}catch(n){t={ok:!1,refused:{code:N(n),details:{}}}}finally{this._capturePending=null}this._applyCaptureResult(t)}_applyCaptureResult(e){if(e.ok){this._captureActionError=null,this._loadCapture();return}let t=e.refused.code,n=Ke(t);this._captureActionError=n!==null?a(this._lang,n,e.refused.details):a(this._lang,"error.generic",{code:t}),this.requestUpdate()}_captureDialogEl(){return this._captureDialog==="capdel"?this.renderRoot.querySelector("pg-capture-delete-dialog"):this._captureDialog==="capre"?this.renderRoot.querySelector("pg-capture-reassign-dialog"):null}_openCaptureDialog(e){this._captureDialog=e,this._captureDialogPending=!1,this._captureDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>this._captureDialogEl()?.open())}_reassignToastName(e,t){return e===null?"":e.kind==="new_device"?t:(e.kind==="candidate"?this._capture?.targets.candidates:this._capture?.targets.devices)?.find(s=>s.id===e.id)?.name??""}async _onCaptureDialogSubmit(e){let t=e.detail,n=this._captureDialog,s=this._capture?.latest?.capture_id??null;if(n===null||s===null||this._captureDialogPending)return;this._captureDialogPending=!0,this._captureDialogError=null,this.requestUpdate();let l,d="";try{if(n==="capdel")l=await ln(this.hass,s);else{let p=t.target??null,u=t.name??"";if(d=this._reassignToastName(p,u),p===null)l={ok:!1,refused:{code:"invalid_request",details:{}}};else{let m=p.kind==="new_device"?u:p.id;l=await dn(this.hass,s,p.kind,m)}}}catch(p){l={ok:!1,refused:{code:N(p),details:{}}}}finally{this._captureDialogPending=!1}this._applyCaptureDialogResult(n,l,d)}_applyCaptureDialogResult(e,t,n){let s=this._captureDialogEl();if(t.ok){this._captureDialog=null,this._captureDialogError=null,this._captureActionError=null,this.requestUpdate(),this.updateComplete.then(()=>{s?.close();let d=e;this.renderRoot.querySelector("pg-toast")?.show(a(this._lang,wt(d),{name:n||a(this._lang,"candidate.unnamed")})),this._loadCapture(),this._focusAfterCapture(e)});return}let l=t.refused.code;if(l==="name_invalid"){this._captureDialogError=null,s?.showNameInvalid?.(),this.requestUpdate();return}if(l==="target_unknown"||l==="target_ambiguous"||l==="not_found"||l==="busy"){this._captureDialog=null,this._captureDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>{s?.close(),this._loadCapture()});return}this._captureDialogError=a(this._lang,"error.generic",{code:l}),this.requestUpdate()}_focusAfterCapture(e){let n=this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot??null;if(e==="capdel"){let m=n?.querySelector("pg-live-capture")?.shadowRoot?.querySelector("h3");m&&(m.setAttribute("tabindex","-1"),m.focus());return}n?.querySelector("pg-capture-result")?.shadowRoot?.querySelectorAll("pg-button")?.[0]?.shadowRoot?.querySelector("button")?.focus()}_clearDeviceDetail(){this._devDetail=null,this._devDetailLoading=!1,this._devDetailError=null,this._devDetailRequestedFor=null,this._pushedHistory=!1}_ensureDeviceDetail(){let e=this._devSelected;e===null||this._devDetailRequestedFor===e||(this._devDetailRequestedFor=e,this._loadDeviceDetail(e))}async _loadDeviceDetail(e){let t=++this._devDetailRequestSeq;this._devDetailLoading=!0,this._devDetailError=null,this.requestUpdate();try{let n=await Gr(this.hass,e);if(t!==this._devDetailRequestSeq)return;this._devSelected===e&&(this._devDetail=n,this._devConflict=!1)}catch(n){if(t!==this._devDetailRequestSeq)return;if(this._devSelected===e){let s=N(n);s==="conflict"?(this._clearDeviceDetail(),this._devSelected=null,this._devConflict=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusDeviceList())):this._devDetailError=s}}finally{t===this._devDetailRequestSeq&&(this._devDetailLoading=!1,this.requestUpdate())}}get _reloadRequired(){return this._info?zr(this._info,{apiVersion:1,bundleHash:ra}):!1}_pushDetailHistory(){try{history.pushState(na,"",location.href),this._pushedHistory=!0}catch{this._pushedHistory=!1}}_leaveNarrowDetail(){if(this._pushedHistory){history.back();return}this._clearDetail(),this._selected=null,this._clearDeviceDetail(),this._devSelected=null,this.requestUpdate()}_dialogEl(){return this._dialog==="rename"?this.renderRoot.querySelector("pg-rename-dialog"):this._dialog==="confirm"?this.renderRoot.querySelector("pg-confirm-dialog"):this._dialog==="merge"?this.renderRoot.querySelector("pg-merge-dialog"):this._dialog==="dismiss"?this.renderRoot.querySelector("pg-dismiss-dialog"):null}_detailName(e){return this._detail?.candidate.name??a(e,"candidate.unnamed")}_showToast(e,t){let n=t||a(this._lang,"candidate.unnamed"),s=a(this._lang,wt(e),{name:n});this.renderRoot.querySelector("pg-toast")?.show(s)}_listEl(){return this.renderRoot.querySelector("pg-candidate-list")}_deviceListEl(){return this.renderRoot.querySelector("pg-devices-tab")?.shadowRoot?.querySelector("pg-device-list")??null}_focusDeviceList(){let t=this.renderRoot.querySelector("pg-banner.conflict")?.shadowRoot?.querySelector(".action");if(t){t.focus();return}if(this._devSelected!==null){this._deviceListEl()?.focusRow(this._devSelected);return}this._deviceListEl()?.focusHeading()}_detailEl(){return this.renderRoot.querySelector("pg-candidate-detail")}async _afterActionApply(e){let t=(this._rows??[]).map(d=>d.signature_id),{select:n,backToList:s,focus:l}=Mn(e,{previousIds:this._actionPreviousIds,removedId:this._actionRemovedId,currentIds:t,wide:this._wide});if(s){let d=this._pushedHistory;this._selected=null,this._clearDetail(),this.requestUpdate(),d&&history.back()}else this._selected=n,n===null?this._clearDetail():this._ensureDetail(),this.requestUpdate();await this.updateComplete,this._focusAfter(l,n)}_focusAfter(e,t){if(e==="rename"){this._detailEl()?.focusAction("rename");return}if(e==="heading"){this._listEl()?.focusHeading();return}t!==null&&this._listEl()?.focusRow(t)}_mergeRows(){let e=this._detail?.candidate.signature_id;return(this._rows??[]).filter(t=>t.signature_id!==e)}_applyActionOutcome(e,t,n){let s=$n(e);if(s.close){let l=this._dialogEl();if(this._dialog=null,this._dialogTarget=null,this._dialogError=null,"refetch"in s){this.requestUpdate(),this.updateComplete.then(async()=>{l?.close(),this._showToast(t,n),await this._loadList(!0)==="ok"&&await this._afterActionApply(t)});return}this._detailError="conflict",this.requestUpdate(),this.updateComplete.then(()=>l?.close());return}if("field"in s){this._dialogError=null,this._dialogEl()?.showNameInvalid?.(),this.requestUpdate();return}if("showGate"in s){this.renderRoot.querySelector("pg-confirm-dialog")?.showGate?.(),this.requestUpdate();return}this._dialogError=s.alert==="error.generic"?a(this._lang,s.alert,{code:s.code}):a(this._lang,s.alert),this.requestUpdate()}_renderLoading(e){return o`
      <section class="state" aria-busy="true">
        <span class="visually-hidden">${a(e,"common.loading")}</span>
        <div class="skeleton" aria-hidden="true">
          ${[0,1,2,3].map(()=>o`<div class="skeleton-row"></div>`)}
        </div>
      </section>
    `}_renderError(e){return o`
      <section class="state">
        <h2 class="pg-heading">${a(e,"error.load_heading")}</h2>
        <p class="state-body pg-body">${a(e,"error.load_body")}</p>
        <pg-button
          variant="text"
          .label=${a(e,"error.retry")}
          @click=${this._onRefresh}
        ></pg-button>
      </section>
    `}_renderNotLoaded(e){return o`
      <section class="state">
        <p class="state-body pg-body">${a(e,"error.not_loaded")}</p>
      </section>
    `}_renderForbidden(e){return o`
      <section class="state">
        <h2 class="pg-heading">${a(e,"forbidden.heading")}</h2>
        <p class="state-body pg-body">${a(e,"forbidden.body")}</p>
      </section>
    `}_renderEmpty(e){return o`
      <section class="state">
        <h2 class="pg-heading">${a(e,"empty.heading")}</h2>
        <p class="state-body pg-body">${a(e,"empty.body")}</p>
        ${this._orphanCount>0?o`<p class="state-body pg-body">
              ${A(e,"orphans",this._orphanCount)}
            </p>`:c}
      </section>
    `}_renderListPane(e,t){return o`
      <div class="list-pane" aria-busy=${t.busy?"true":c}>
        ${t.busy?o`<span class="visually-hidden">${a(e,"common.loading")}</span>`:c}
        <pg-candidate-list
          .lang=${e}
          .rows=${t.rows}
          .total=${this._total}
          .truncated=${this._truncated}
          .selected=${this._selected}
          @pg-select=${this._onSelect}
        ></pg-candidate-list>
      </div>
    `}_renderDetailLoading(e){return o`
      <div aria-busy="true">
        <span class="visually-hidden">${a(e,"common.loading")}</span>
        <div class="detail-placeholder" aria-hidden="true"></div>
      </div>
    `}_renderDetailError(e){let t=xn(this._detailError??"unknown"),n="error"in t?a(e,t.error.key,{code:t.error.code}):a(e,"banner.conflict");return o`
      <div class="detail-error">
        <p class="pg-body">${n}</p>
        <pg-button
          variant="text"
          .label=${a(e,"error.retry")}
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
        .disabled=${Ce({connected:this.hass.connected===!0,pending:this._dialogPending})}
        @pg-check=${this._onRetryDetail}
        @pg-action=${this._onAction}
      ></pg-candidate-detail>`:this._detailError!==null?this._renderDetailError(e):this._renderDetailLoading(e)}_renderCompare(e){let t=this._compareView();return t===null?c:o`<pg-compare
      .lang=${e}
      .tz=${this.hass.config.time_zone}
      .a=${t.a}
      .b=${t.b}
      .diff=${t.diff}
      .stepComparable=${t.stepComparable}
      .loading=${t.loading}
      .error=${t.error}
      .disabled=${Ce({connected:this.hass.connected===!0,pending:!1})}
      @pg-change=${this._onCompareChange}
      @pg-close=${this._onCloseCompare}
      @pg-reread=${this._onCompareReread}
    ></pg-compare>`}_renderPopulated(e,t){let n=this._comparing;return this._wide?o`
        ${this._renderListPane(e,t)}
        <section class="detail-pane">
          ${n?this._renderCompare(e):this._selected!==null?this._renderDetail(e):o`<p class="pg-body">${a(e,"detail.empty")}</p>`}
        </section>
      `:n?o`<section class="detail-pane">
        ${this._renderCompare(e)}
      </section>`:this._selected!==null?o`<section class="detail-pane">
        ${this._renderDetail(e)}
      </section>`:this._renderListPane(e,t)}_actionErrorText(e){let t=this._actionError;return t==="not_loaded"?a(e,"error.not_loaded"):a(e,"error.generic",{code:t??"unknown"})}_renderBanner(e,t){switch(e){case"reload_required":return o`<pg-banner
          class="reload-required"
          variant="info"
          .text=${a(t,"banner.reload_required")}
          .actionLabel=${a(t,"banner.reload_action")}
          @pg-action=${this._onReload}
        ></pg-banner>`;case"offline":return o`<pg-banner
          class="offline"
          variant="info"
          .text=${a(t,"banner.offline")}
        ></pg-banner>`;case"conflict":return o`<pg-banner
          class="conflict"
          variant="danger"
          .text=${a(t,"banner.conflict")}
          .actionLabel=${a(t,"banner.conflict_action")}
          @pg-action=${this._onBannerReload}
        ></pg-banner>`;case"action_error":return o`<pg-banner
          class="action-error"
          variant="danger"
          .text=${this._actionErrorText(t)}
        ></pg-banner>`}}_renderBanners(e){let t=Dn({reloadRequired:this._reloadRequired,offline:this.hass.connected!==!0,conflict:this._detailError==="conflict"||this._devConflict||this._captureConflict,actionError:this._actionError!==null});return t.length===0?c:o`<div class="banners">
      ${t.map(n=>this._renderBanner(n,e))}
    </div>`}_renderState(e,t){switch(t.kind){case"loading":return this._renderLoading(e);case"error":return this._renderError(e);case"not_loaded":return this._renderNotLoaded(e);case"forbidden":return this._renderForbidden(e);case"empty":return this._renderEmpty(e);default:return this._renderPopulated(e,t)}}render(){if(!this.hass)return c;let e=this._lang,t=Ue({rows:this._rows,loading:this._loading,error:this._error}),n=t.kind==="populated"&&this._wide,s=!this._wide&&(this._comparing||this._selected!==null||this._devSelected!==null),l=this._compareA?.name??a(e,"candidate.unnamed"),d=typeof document<"u"&&getComputedStyle(document.documentElement).direction==="rtl";return o`
      <pg-toolbar
        .hass=${this.hass}
        .narrow=${this.narrow}
        .showBack=${s}
        .refreshLabel=${this._tab==="review"&&!this._comparing?a(e,"nav.refresh"):a(e,"nav.refresh_tab")}
        .backLabel=${this._comparing?a(e,"nav.back_compare",{name:l}):this._tab==="review"?a(e,"nav.back"):a(e,"nav.back_devices")}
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
                  .disabled=${Ce({connected:this.hass.connected===!0,pending:this._capturePending!==null})}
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
                .disabled=${Ce({connected:this.hass.connected===!0,pending:this._dialogPending})}
                @pg-select=${this._onDeviceSelect}
                @pg-retry=${this._onRetryDevices}
                @pg-report-retry=${this._onRetryReport}
                @pg-check=${this._onRetryDeviceDetail}
                @pg-action=${this._onAction}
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
        .heading=${a(e,"rename.title")}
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
        .heading=${a(e,"confirm.title")}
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
        .heading=${a(e,"merge.title",{name:this._detailName(e)})}
        .rows=${this._mergeRows()}
        .targetId=${this._detail?.candidate.signature_id??""}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-merge-dialog>
      <pg-dismiss-dialog
        .lang=${e}
        .dialogKind=${"dismiss"}
        .heading=${a(e,"dismiss.title",{name:this._detailName(e)})}
        .pending=${this._dialogPending}
        .errorText=${this._dialogError}
        @pg-submit=${this._onDialogSubmit}
        @pg-cancel=${this._onDialogCancel}
      ></pg-dismiss-dialog>
      <pg-compare-dialog
        .lang=${e}
        .heading=${a(e,"compare.title",{name:this._compareOpener?.name??a(e,"candidate.unnamed")})}
        .candidates=${this._candidatePicks()}
        .devices=${this._devicePicks()}
        .opener=${this._compareOpener?{kind:this._compareOpener.kind,id:this._compareOpener.id}:null}
        .pending=${!1}
        .errorText=${h.devices.error?a(e,"error.generic",{code:h.devices.error}):null}
        @pg-submit=${this._onCompareSubmit}
        @pg-cancel=${this._onCompareCancel}
      ></pg-compare-dialog>
      <pg-capture-delete-dialog
        .lang=${e}
        .dialogKind=${"capdel"}
        .heading=${a(e,"capdel.title")}
        .pending=${this._captureDialogPending}
        .errorText=${this._captureDialogError}
        @pg-submit=${this._onCaptureDialogSubmit}
        @pg-cancel=${this._onCaptureDialogCancel}
      ></pg-capture-delete-dialog>
      <pg-capture-reassign-dialog
        .lang=${e}
        .dialogKind=${"capre"}
        .heading=${a(e,"capre.title")}
        .targets=${this._capture?.targets??null}
        .initialTarget=${h.capture.target}
        .initialName=${h.capture.newName}
        .pending=${this._captureDialogPending}
        .errorText=${this._captureDialogError}
        @pg-submit=${this._onCaptureDialogSubmit}
        @pg-cancel=${this._onCaptureDialogCancel}
      ></pg-capture-reassign-dialog>
    `}};customElements.get("powerguesser-panel")||customElements.define("powerguesser-panel",hr);export{hr as PowerguesserPanel};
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
