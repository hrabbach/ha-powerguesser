var st=globalThis,at=st.ShadowRoot&&(st.ShadyCSS===void 0||st.ShadyCSS.nativeShadow)&&"adoptedStyleSheets"in Document.prototype&&"replace"in CSSStyleSheet.prototype,Ft=Symbol(),ci=new WeakMap,Le=class{constructor(n,e,t){if(this._$cssResult$=!0,t!==Ft)throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");this.cssText=n,this.t=e}get styleSheet(){let n=this.o,e=this.t;if(at&&n===void 0){let t=e!==void 0&&e.length===1;t&&(n=ci.get(e)),n===void 0&&((this.o=n=new CSSStyleSheet).replaceSync(this.cssText),t&&ci.set(e,n))}return n}toString(){return this.cssText}},ui=s=>new Le(typeof s=="string"?s:s+"",void 0,Ft),h=(s,...n)=>{let e=s.length===1?s[0]:n.reduce((t,r,a)=>t+(l=>{if(l._$cssResult$===!0)return l.cssText;if(typeof l=="number")return l;throw Error("Value passed to 'css' function must be a 'css' function result: "+l+". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.")})(r)+s[a+1],s[0]);return new Le(e,s,Ft)},pi=(s,n)=>{if(at)s.adoptedStyleSheets=n.map(e=>e instanceof CSSStyleSheet?e:e.styleSheet);else for(let e of n){let t=document.createElement("style"),r=st.litNonce;r!==void 0&&t.setAttribute("nonce",r),t.textContent=e.cssText,s.appendChild(t)}},Wt=at?s=>s:s=>s instanceof CSSStyleSheet?(n=>{let e="";for(let t of n.cssRules)e+=t.cssText;return ui(e)})(s):s;var{is:nl,defineProperty:rl,getOwnPropertyDescriptor:il,getOwnPropertyNames:sl,getOwnPropertySymbols:al,getPrototypeOf:ol}=Object,ot=globalThis,hi=ot.trustedTypes,ll=hi?hi.emptyScript:"",dl=ot.reactiveElementPolyfillSupport,Ce=(s,n)=>s,Gt={toAttribute(s,n){switch(n){case Boolean:s=s?ll:null;break;case Object:case Array:s=s==null?s:JSON.stringify(s)}return s},fromAttribute(s,n){let e=s;switch(n){case Boolean:e=s!==null;break;case Number:e=s===null?null:Number(s);break;case Object:case Array:try{e=JSON.parse(s)}catch{e=null}}return e}},mi=(s,n)=>!nl(s,n),gi={attribute:!0,type:String,converter:Gt,reflect:!1,useDefault:!1,hasChanged:mi};Symbol.metadata??=Symbol("metadata"),ot.litPropertyMetadata??=new WeakMap;var Y=class extends HTMLElement{static addInitializer(n){this._$Ei(),(this.l??=[]).push(n)}static get observedAttributes(){return this.finalize(),this._$Eh&&[...this._$Eh.keys()]}static createProperty(n,e=gi){if(e.state&&(e.attribute=!1),this._$Ei(),this.prototype.hasOwnProperty(n)&&((e=Object.create(e)).wrapped=!0),this.elementProperties.set(n,e),!e.noAccessor){let t=Symbol(),r=this.getPropertyDescriptor(n,t,e);r!==void 0&&rl(this.prototype,n,r)}}static getPropertyDescriptor(n,e,t){let{get:r,set:a}=il(this.prototype,n)??{get(){return this[e]},set(l){this[e]=l}};return{get:r,set(l){let c=r?.call(this);a?.call(this,l),this.requestUpdate(n,c,t)},configurable:!0,enumerable:!0}}static getPropertyOptions(n){return this.elementProperties.get(n)??gi}static _$Ei(){if(this.hasOwnProperty(Ce("elementProperties")))return;let n=ol(this);n.finalize(),n.l!==void 0&&(this.l=[...n.l]),this.elementProperties=new Map(n.elementProperties)}static finalize(){if(this.hasOwnProperty(Ce("finalized")))return;if(this.finalized=!0,this._$Ei(),this.hasOwnProperty(Ce("properties"))){let e=this.properties,t=[...sl(e),...al(e)];for(let r of t)this.createProperty(r,e[r])}let n=this[Symbol.metadata];if(n!==null){let e=litPropertyMetadata.get(n);if(e!==void 0)for(let[t,r]of e)this.elementProperties.set(t,r)}this._$Eh=new Map;for(let[e,t]of this.elementProperties){let r=this._$Eu(e,t);r!==void 0&&this._$Eh.set(r,e)}this.elementStyles=this.finalizeStyles(this.styles)}static finalizeStyles(n){let e=[];if(Array.isArray(n)){let t=new Set(n.flat(1/0).reverse());for(let r of t)e.unshift(Wt(r))}else n!==void 0&&e.push(Wt(n));return e}static _$Eu(n,e){let t=e.attribute;return t===!1?void 0:typeof t=="string"?t:typeof n=="string"?n.toLowerCase():void 0}constructor(){super(),this._$Ep=void 0,this.isUpdatePending=!1,this.hasUpdated=!1,this._$Em=null,this._$Ev()}_$Ev(){this._$ES=new Promise(n=>this.enableUpdating=n),this._$AL=new Map,this._$E_(),this.requestUpdate(),this.constructor.l?.forEach(n=>n(this))}addController(n){(this._$EO??=new Set).add(n),this.renderRoot!==void 0&&this.isConnected&&n.hostConnected?.()}removeController(n){this._$EO?.delete(n)}_$E_(){let n=new Map,e=this.constructor.elementProperties;for(let t of e.keys())this.hasOwnProperty(t)&&(n.set(t,this[t]),delete this[t]);n.size>0&&(this._$Ep=n)}createRenderRoot(){let n=this.shadowRoot??this.attachShadow(this.constructor.shadowRootOptions);return pi(n,this.constructor.elementStyles),n}connectedCallback(){this.renderRoot??=this.createRenderRoot(),this.enableUpdating(!0),this._$EO?.forEach(n=>n.hostConnected?.())}enableUpdating(n){}disconnectedCallback(){this._$EO?.forEach(n=>n.hostDisconnected?.())}attributeChangedCallback(n,e,t){this._$AK(n,t)}_$ET(n,e){let t=this.constructor.elementProperties.get(n),r=this.constructor._$Eu(n,t);if(r!==void 0&&t.reflect===!0){let a=(t.converter?.toAttribute!==void 0?t.converter:Gt).toAttribute(e,t.type);this._$Em=n,a==null?this.removeAttribute(r):this.setAttribute(r,a),this._$Em=null}}_$AK(n,e){let t=this.constructor,r=t._$Eh.get(n);if(r!==void 0&&this._$Em!==r){let a=t.getPropertyOptions(r),l=typeof a.converter=="function"?{fromAttribute:a.converter}:a.converter?.fromAttribute!==void 0?a.converter:Gt;this._$Em=r;let c=l.fromAttribute(e,a.type);this[r]=c??this._$Ej?.get(r)??c,this._$Em=null}}requestUpdate(n,e,t,r=!1,a){if(n!==void 0){let l=this.constructor;if(r===!1&&(a=this[n]),t??=l.getPropertyOptions(n),!((t.hasChanged??mi)(a,e)||t.useDefault&&t.reflect&&a===this._$Ej?.get(n)&&!this.hasAttribute(l._$Eu(n,t))))return;this.C(n,e,t)}this.isUpdatePending===!1&&(this._$ES=this._$EP())}C(n,e,{useDefault:t,reflect:r,wrapped:a},l){t&&!(this._$Ej??=new Map).has(n)&&(this._$Ej.set(n,l??e??this[n]),a!==!0||l!==void 0)||(this._$AL.has(n)||(this.hasUpdated||t||(e=void 0),this._$AL.set(n,e)),r===!0&&this._$Em!==n&&(this._$Eq??=new Set).add(n))}async _$EP(){this.isUpdatePending=!0;try{await this._$ES}catch(e){Promise.reject(e)}let n=this.scheduleUpdate();return n!=null&&await n,!this.isUpdatePending}scheduleUpdate(){return this.performUpdate()}performUpdate(){if(!this.isUpdatePending)return;if(!this.hasUpdated){if(this.renderRoot??=this.createRenderRoot(),this._$Ep){for(let[r,a]of this._$Ep)this[r]=a;this._$Ep=void 0}let t=this.constructor.elementProperties;if(t.size>0)for(let[r,a]of t){let{wrapped:l}=a,c=this[r];l!==!0||this._$AL.has(r)||c===void 0||this.C(r,void 0,a,c)}}let n=!1,e=this._$AL;try{n=this.shouldUpdate(e),n?(this.willUpdate(e),this._$EO?.forEach(t=>t.hostUpdate?.()),this.update(e)):this._$EM()}catch(t){throw n=!1,this._$EM(),t}n&&this._$AE(e)}willUpdate(n){}_$AE(n){this._$EO?.forEach(e=>e.hostUpdated?.()),this.hasUpdated||(this.hasUpdated=!0,this.firstUpdated(n)),this.updated(n)}_$EM(){this._$AL=new Map,this.isUpdatePending=!1}get updateComplete(){return this.getUpdateComplete()}getUpdateComplete(){return this._$ES}shouldUpdate(n){return!0}update(n){this._$Eq&&=this._$Eq.forEach(e=>this._$ET(e,this[e])),this._$EM()}updated(n){}firstUpdated(n){}};Y.elementStyles=[],Y.shadowRootOptions={mode:"open"},Y[Ce("elementProperties")]=new Map,Y[Ce("finalized")]=new Map,dl?.({ReactiveElement:Y}),(ot.reactiveElementVersions??=[]).push("2.1.2");var en=globalThis,fi=s=>s,lt=en.trustedTypes,vi=lt?lt.createPolicy("lit-html",{createHTML:s=>s}):void 0,xi="$lit$",re=`lit$${Math.random().toFixed(9).slice(2)}$`,$i="?"+re,cl=`<${$i}>`,de=document,De=()=>de.createComment(""),Pe=s=>s===null||typeof s!="object"&&typeof s!="function",tn=Array.isArray,ul=s=>tn(s)||typeof s?.[Symbol.iterator]=="function",jt=`[ 	
\f\r]`,Te=/<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g,_i=/-->/g,bi=/>/g,oe=RegExp(`>|${jt}(?:([^\\s"'>=/]+)(${jt}*=${jt}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`,"g"),wi=/'/g,yi=/"/g,Si=/^(?:script|style|textarea|title)$/i,nn=s=>(n,...e)=>({_$litType$:s,strings:n,values:e}),o=nn(1),S=nn(2),qd=nn(3),ce=Symbol.for("lit-noChange"),d=Symbol.for("lit-nothing"),ki=new WeakMap,le=de.createTreeWalker(de,129);function Ei(s,n){if(!tn(s)||!s.hasOwnProperty("raw"))throw Error("invalid template strings array");return vi!==void 0?vi.createHTML(n):n}var pl=(s,n)=>{let e=s.length-1,t=[],r,a=n===2?"<svg>":n===3?"<math>":"",l=Te;for(let c=0;c<e;c++){let u=s[c],p,f,_=-1,y=0;for(;y<u.length&&(l.lastIndex=y,f=l.exec(u),f!==null);)y=l.lastIndex,l===Te?f[1]==="!--"?l=_i:f[1]!==void 0?l=bi:f[2]!==void 0?(Si.test(f[2])&&(r=RegExp("</"+f[2],"g")),l=oe):f[3]!==void 0&&(l=oe):l===oe?f[0]===">"?(l=r??Te,_=-1):f[1]===void 0?_=-2:(_=l.lastIndex-f[2].length,p=f[1],l=f[3]===void 0?oe:f[3]==='"'?yi:wi):l===yi||l===wi?l=oe:l===_i||l===bi?l=Te:(l=oe,r=void 0);let k=l===oe&&s[c+1].startsWith("/>")?" ":"";a+=l===Te?u+cl:_>=0?(t.push(p),u.slice(0,_)+xi+u.slice(_)+re+k):u+re+(_===-2?c:k)}return[Ei(s,a+(s[e]||"<?>")+(n===2?"</svg>":n===3?"</math>":"")),t]},Ae=class s{constructor({strings:n,_$litType$:e},t){let r;this.parts=[];let a=0,l=0,c=n.length-1,u=this.parts,[p,f]=pl(n,e);if(this.el=s.createElement(p,t),le.currentNode=this.el.content,e===2||e===3){let _=this.el.content.firstChild;_.replaceWith(..._.childNodes)}for(;(r=le.nextNode())!==null&&u.length<c;){if(r.nodeType===1){if(r.hasAttributes())for(let _ of r.getAttributeNames())if(_.endsWith(xi)){let y=f[l++],k=r.getAttribute(_).split(re),R=/([.?@])?(.*)/.exec(y);u.push({type:1,index:a,name:R[2],strings:k,ctor:R[1]==="."?Yt:R[1]==="?"?Jt:R[1]==="@"?Xt:_e}),r.removeAttribute(_)}else _.startsWith(re)&&(u.push({type:6,index:a}),r.removeAttribute(_));if(Si.test(r.tagName)){let _=r.textContent.split(re),y=_.length-1;if(y>0){r.textContent=lt?lt.emptyScript:"";for(let k=0;k<y;k++)r.append(_[k],De()),le.nextNode(),u.push({type:2,index:++a});r.append(_[y],De())}}}else if(r.nodeType===8)if(r.data===$i)u.push({type:2,index:a});else{let _=-1;for(;(_=r.data.indexOf(re,_+1))!==-1;)u.push({type:7,index:a}),_+=re.length-1}a++}}static createElement(n,e){let t=de.createElement("template");return t.innerHTML=n,t}};function ve(s,n,e=s,t){if(n===ce)return n;let r=t!==void 0?e._$Co?.[t]:e._$Cl,a=Pe(n)?void 0:n._$litDirective$;return r?.constructor!==a&&(r?._$AO?.(!1),a===void 0?r=void 0:(r=new a(s),r._$AT(s,e,t)),t!==void 0?(e._$Co??=[])[t]=r:e._$Cl=r),r!==void 0&&(n=ve(s,r._$AS(s,n.values),r,t)),n}var Zt=class{constructor(n,e){this._$AV=[],this._$AN=void 0,this._$AD=n,this._$AM=e}get parentNode(){return this._$AM.parentNode}get _$AU(){return this._$AM._$AU}u(n){let{el:{content:e},parts:t}=this._$AD,r=(n?.creationScope??de).importNode(e,!0);le.currentNode=r;let a=le.nextNode(),l=0,c=0,u=t[0];for(;u!==void 0;){if(l===u.index){let p;u.type===2?p=new ze(a,a.nextSibling,this,n):u.type===1?p=new u.ctor(a,u.name,u.strings,this,n):u.type===6&&(p=new Qt(a,this,n)),this._$AV.push(p),u=t[++c]}l!==u?.index&&(a=le.nextNode(),l++)}return le.currentNode=de,r}p(n){let e=0;for(let t of this._$AV)t!==void 0&&(t.strings!==void 0?(t._$AI(n,t,e),e+=t.strings.length-2):t._$AI(n[e])),e++}},ze=class s{get _$AU(){return this._$AM?._$AU??this._$Cv}constructor(n,e,t,r){this.type=2,this._$AH=d,this._$AN=void 0,this._$AA=n,this._$AB=e,this._$AM=t,this.options=r,this._$Cv=r?.isConnected??!0}get parentNode(){let n=this._$AA.parentNode,e=this._$AM;return e!==void 0&&n?.nodeType===11&&(n=e.parentNode),n}get startNode(){return this._$AA}get endNode(){return this._$AB}_$AI(n,e=this){n=ve(this,n,e),Pe(n)?n===d||n==null||n===""?(this._$AH!==d&&this._$AR(),this._$AH=d):n!==this._$AH&&n!==ce&&this._(n):n._$litType$!==void 0?this.$(n):n.nodeType!==void 0?this.T(n):ul(n)?this.k(n):this._(n)}O(n){return this._$AA.parentNode.insertBefore(n,this._$AB)}T(n){this._$AH!==n&&(this._$AR(),this._$AH=this.O(n))}_(n){this._$AH!==d&&Pe(this._$AH)?this._$AA.nextSibling.data=n:this.T(de.createTextNode(n)),this._$AH=n}$(n){let{values:e,_$litType$:t}=n,r=typeof t=="number"?this._$AC(n):(t.el===void 0&&(t.el=Ae.createElement(Ei(t.h,t.h[0]),this.options)),t);if(this._$AH?._$AD===r)this._$AH.p(e);else{let a=new Zt(r,this),l=a.u(this.options);a.p(e),this.T(l),this._$AH=a}}_$AC(n){let e=ki.get(n.strings);return e===void 0&&ki.set(n.strings,e=new Ae(n)),e}k(n){tn(this._$AH)||(this._$AH=[],this._$AR());let e=this._$AH,t,r=0;for(let a of n)r===e.length?e.push(t=new s(this.O(De()),this.O(De()),this,this.options)):t=e[r],t._$AI(a),r++;r<e.length&&(this._$AR(t&&t._$AB.nextSibling,r),e.length=r)}_$AR(n=this._$AA.nextSibling,e){for(this._$AP?.(!1,!0,e);n!==this._$AB;){let t=fi(n).nextSibling;fi(n).remove(),n=t}}setConnected(n){this._$AM===void 0&&(this._$Cv=n,this._$AP?.(n))}},_e=class{get tagName(){return this.element.tagName}get _$AU(){return this._$AM._$AU}constructor(n,e,t,r,a){this.type=1,this._$AH=d,this._$AN=void 0,this.element=n,this.name=e,this._$AM=r,this.options=a,t.length>2||t[0]!==""||t[1]!==""?(this._$AH=Array(t.length-1).fill(new String),this.strings=t):this._$AH=d}_$AI(n,e=this,t,r){let a=this.strings,l=!1;if(a===void 0)n=ve(this,n,e,0),l=!Pe(n)||n!==this._$AH&&n!==ce,l&&(this._$AH=n);else{let c=n,u,p;for(n=a[0],u=0;u<a.length-1;u++)p=ve(this,c[t+u],e,u),p===ce&&(p=this._$AH[u]),l||=!Pe(p)||p!==this._$AH[u],p===d?n=d:n!==d&&(n+=(p??"")+a[u+1]),this._$AH[u]=p}l&&!r&&this.j(n)}j(n){n===d?this.element.removeAttribute(this.name):this.element.setAttribute(this.name,n??"")}},Yt=class extends _e{constructor(){super(...arguments),this.type=3}j(n){this.element[this.name]=n===d?void 0:n}},Jt=class extends _e{constructor(){super(...arguments),this.type=4}j(n){this.element.toggleAttribute(this.name,!!n&&n!==d)}},Xt=class extends _e{constructor(n,e,t,r,a){super(n,e,t,r,a),this.type=5}_$AI(n,e=this){if((n=ve(this,n,e,0)??d)===ce)return;let t=this._$AH,r=n===d&&t!==d||n.capture!==t.capture||n.once!==t.once||n.passive!==t.passive,a=n!==d&&(t===d||r);r&&this.element.removeEventListener(this.name,this,t),a&&this.element.addEventListener(this.name,this,n),this._$AH=n}handleEvent(n){typeof this._$AH=="function"?this._$AH.call(this.options?.host??this.element,n):this._$AH.handleEvent(n)}},Qt=class{constructor(n,e,t){this.element=n,this.type=6,this._$AN=void 0,this._$AM=e,this.options=t}get _$AU(){return this._$AM._$AU}_$AI(n){ve(this,n)}};var hl=en.litHtmlPolyfillSupport;hl?.(Ae,ze),(en.litHtmlVersions??=[]).push("3.3.3");var Ri=(s,n,e)=>{let t=e?.renderBefore??n,r=t._$litPart$;if(r===void 0){let a=e?.renderBefore??null;t._$litPart$=r=new ze(n.insertBefore(De(),a),a,void 0,e??{})}return r._$AI(s),r};var rn=globalThis,g=class extends Y{constructor(){super(...arguments),this.renderOptions={host:this},this._$Do=void 0}createRenderRoot(){let n=super.createRenderRoot();return this.renderOptions.renderBefore??=n.firstChild,n}update(n){let e=this.render();this.hasUpdated||(this.renderOptions.isConnected=this.isConnected),super.update(n),this._$Do=Ri(e,this.renderRoot,this.renderOptions)}connectedCallback(){super.connectedCallback(),this._$Do?.setConnected(!0)}disconnectedCallback(){super.disconnectedCallback(),this._$Do?.setConnected(!1)}render(){return ce}};g._$litElement$=!0,g.finalized=!0,rn.litElementHydrateSupport?.({LitElement:g});var gl=rn.litElementPolyfillSupport;gl?.({LitElement:g});(rn.litElementVersions??=[]).push("4.2.2");var m=h`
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
`;var dt={"app.title":"PowerGuesser","nav.menu":"Open sidebar","nav.back":"Back to candidates","nav.refresh":"Refresh candidates","common.na":"n/a","common.loading":"Loading","list.heading_count":"Candidates ({n})","list.note":"Ranked by the share of unexplained energy they explain. The figures are local consistency checks, not measured accuracy.","list.truncated":"Showing {shown} of {total} candidates.","candidate.unnamed":"Unnamed candidate","row.share":"{pct} % of residual energy","row.examples.one":"1 captured example","row.examples.other":"{n} captured examples","row.runs.one":"1 run","row.runs.other":"{n} runs","chip.preview":"Preview","chip.capture":"From captures","chip.overlaps":"Overlaps {device}","chip.overlaps_unknown":"Overlaps a confirmed device","chip.resembles":"Resembles {device}","chip.resembles_unknown":"Resembles a confirmed device","chip.resembles_overlaps":"Resembles and overlaps {device}","chip.resembles_overlaps_unknown":"Resembles and overlaps a confirmed device","chip.similar_dismissed":"Similar to a dismissed candidate","chip.merged":"{n} merged","chip.plug_session":"Plug session active","resembles.col_this":"This candidate","resembles.col_device_unknown":"Confirmed device","resembles.table_label":"Typical step and typical duration of this candidate and {device}","resembles.device_generic":"a confirmed device","resembles.compare":"Compare with {device}","resembles.compare_unknown":"Compare with the confirmed device","resembles.merge":"Merge into {device}…","resembles.merge_unknown":"Merge into the confirmed device…","resembles.note":"Nothing is merged unless you confirm it.","detail.empty":"Select a candidate to see its evidence.","detail.share_validated":"Explains {train} % of residual energy (training {train} %, validation {val} %)","detail.share_preview":"Explains {train} % of residual energy","detail.examples.one":"Based on 1 captured example","detail.examples.other":"Based on {n} captured examples","detail.preview_note":"Preview, not yet validated: based on less than 21 days of data. Its estimates are provisional.","action.confirm":"Confirm as device","action.rename":"Rename candidate","action.merge":"Merge candidates…","action.dismiss":"Dismiss candidate","evidence.heading":"Evidence","evidence.caveat":"Heuristics, not accuracy","evidence.pending":"Evidence is being computed in the background. Check again in a few minutes.","evidence.pending_action":"Check again","evidence.failed":"Evidence unavailable, will retry at the next learning run.","evidence.recomputing":"Dismissed runs are already left out of the runs, counts and heatmap. The stored figures are being refreshed in the background after a dismissal or restore; some figures update only after that refresh.","ov.runs":"Runs","ov.captured":"Captured","ov.first":"First run","ov.last":"Last run","ov.observed":"Days observed","ov.observed_value":"{observed} of {days}","ov.tz":"Time zone","runs.heading":"Recent runs, newest first","runs.none":"No runs yet","runs.col.when":"When","runs.col.duration":"Duration","runs.col.step":"Step","runs.col.energy":"Energy","runs.col.source":"Source","runs.source.detected":"Detected","runs.source.captured":"Captured","runs.source.captured_unmatched":"Captured, not matched by the detector","runs.more":"…and {n} more","runs.show_all":"Show all {n}","runs.show_less":"Show fewer","runs.col.action":"Action","runs.all_dismissed":"Every run is dismissed. Restore runs under Dismissed to use them again.","rhythm.heading":"Rhythm","rhythm.too_few":"Too few runs yet ({n} of {min} needed)","rhythm.freq":"Frequency","rhythm.freq_value":"about {perDay} per day ({perWeek} per week)","rhythm.tod":"Time of day","rhythm.tod_range":"mostly {from}–{to}","rhythm.tod_none":"no fixed time of day","rhythm.weekdays":"Weekdays","rhythm.weekdays_top":"most often {days}","rhythm.weekdays_flat":"spread over the week","rhythm.gap":"Typical gap","rhythm.basis":"From {n} runs over {d} observed days","profile.heading":"Profile","profile.step":"Typical step","profile.duration":"Typical duration","profile.per_run":"Energy per run","profile.per_day":"Energy per day","profile.phase":"Phase","hints.heading":"Hints (heuristic)","hints.none":"None triggered","hint.few_runs":"Few runs ({n})","hint.wide_step_spread":"Step size varies widely","hint.short_coverage":"Short coverage ({d} observed days)","hint.unknown":"Other hint ({code})","confirm.title":"Confirm device","confirm.body":"Confirming creates a device with power and energy sensors that PowerGuesser estimates locally.","confirm.field":"Device name","confirm.warn_preview":"Unvalidated: this candidate is based on less than 21 days of data. Its estimates are provisional.","confirm.warn_gate":"Preview from captures: based on {runs}; confirming needs at least {required}, or tick Confirm anyway.","runs_captured.one":"1 captured run","runs_captured.other":"{n} captured runs","confirm.anyway":"Confirm anyway","confirm.cta":"Confirm device","confirm.cancel":"Cancel confirmation","confirm.pending":"Confirming…","rename.title":"Rename candidate","rename.field":"Name","rename.first_seen":"First seen as: {label}","rename.cta":"Save name","rename.cancel":"Cancel rename","rename.pending":"Saving name…","name.invalid":"Enter a name of 1 to 64 characters without control characters.","merge.title":"Merge into {name}","merge.body":"The selected candidates are combined into this one. They will no longer be listed, and later learning runs map them to this candidate. The shares and scores shown update at the next learning run.","merge.field":"Candidates to merge into this one","merge.none_selected":"Select at least one candidate.","merge.cta":"Merge candidates","merge.cancel":"Cancel merge","merge.pending":"Merging…","dismiss.title":"Dismiss {name}?","dismiss.body":"It disappears from this list and cannot be restored from here.","dismiss.cta":"Dismiss candidate","dismiss.cancel":"Keep candidate","dismiss.pending":"Dismissing…","occ.dismiss":"Dismiss run","occ.dismiss_aria":"Dismiss run from {when}","occ.dismiss_pending":"Dismissing…","occ.undo":"Undo","occ.restore":"Restore run","occ.restore_aria":"Restore run from {when}","occ.restore_pending":"Restoring…","occ.section":"Dismissed ({n})","occ.list_label":"Dismissed runs ({n})","occ.global_note":"Dismissed runs are left out of learning, refits and LLM examples for every candidate and device, not only this one. They stay in the buffer, and validation figures do not change.","occ.from_here":"Dismissed here","occ.from_other":"Dismissed from {name}","occ.from_gone":"Dismissed from a candidate or device that no longer exists","occ.below_min.one":"Too few runs remain after this dismissal: 1, fewer than the {min} needed for dependable results. Restore runs or wait for more.","occ.below_min.other":"Too few runs remain after this dismissal: {n}, fewer than the {min} needed for dependable results. Restore runs or wait for more.","occcfm.title":"Dismiss the plug-labelled capture from {when}?","occcfm.body":"This run is a capture labelled by a smart plug, so it is measured ground truth. Dismissing it leaves it out of learning, refits and LLM examples for every candidate and device. It stays in the buffer, validation figures do not change, and you can restore it under Dismissed.","occcfm.cta":"Dismiss run","occcfm.cancel":"Keep run","toast.confirmed":"“{name}” confirmed as a device.","toast.renamed":"Renamed to “{name}”.","toast.merged":"Candidates merged into “{name}”.","toast.dismissed":"“{name}” dismissed.","banner.reload_required":"PowerGuesser was updated. Reload this page to use the new version.","banner.reload_action":"Reload page","banner.offline":"Connection to Home Assistant lost. Actions are unavailable until it returns.","banner.conflict":"This candidate changed or is no longer available because a learning run replaced it. Reload the list, then try again.","banner.conflict_action":"Reload list","error.generic":"The action failed. Try again. ({code})","error.not_loaded":"PowerGuesser is not running. Reload the integration, then try again.","error.load_heading":"Could not load candidates","error.load_body":"Check that PowerGuesser is loaded and the connection to Home Assistant is up, then try again.","error.retry":"Try again","empty.heading":"No candidates to review yet","empty.body":"Run learning first. Candidates appear here once a learning run has found repeating loads.","orphans.one":"1 captured run has no target. Reassign or delete it with the PowerGuesser capture actions.","orphans.other":"{n} captured runs have no target. Reassign or delete them with the PowerGuesser capture actions.","forbidden.heading":"Administrator access required","forbidden.body":"Only administrators can review PowerGuesser candidates.","chart.unit":"W","chart.gap_legend":"No data","traces.heading":"Power traces","traces.intro":"Raw power around each run, starting at the switch-on step, so you can judge whether runs look alike.","traces.load":"Load power traces","traces.hide":"Hide power traces","traces.need_evidence":"Available once the evidence is ready.","traces.view_multiples":"Small multiples","traces.view_overlay":"Overlay","traces.shown":"Showing {shown} of {total} stored runs, newest first.","traces.all.one":"The only stored run is shown.","traces.all.other":"All {n} stored runs are shown.","traces.more.one":"Load 1 more","traces.more.other":"Load {n} more","traces.loading_more":"Loading…","traces.scale":"Same scale in every panel: 0 to {x} since switch-on, 0 to {y} W.","traces.axis_x":"Time since switch-on","traces.none":"No runs to show yet. New runs appear here when PowerGuesser detects this pattern again.","traces.aged_tile":"Power data aged out of the buffer","traces.aged_all":"None of these runs has power data left in the 90-day buffer.","traces.gaps":"Gap in data","traces.error":"Could not load the power traces.","traces.tile_label":"Run {when}: {duration}, {step}, peak {peak}","traces.overlay_label":"{n} runs overlaid, peak up to {peak}","traces.overlay_dismiss_hint":"To dismiss a run, use Small multiples or Recent runs.","traces.dismissed_note.one":"1 dismissed run is hidden here. See Dismissed under Recent runs.","traces.dismissed_note.other":"{n} dismissed runs are hidden here. See Dismissed under Recent runs.","traces.all_dismissed":"Every stored run is dismissed.","traces.no_loaded_runs":"No loaded runs are left; the rest are dismissed. Load again to read the current runs.","heat.heading":"Weekday and hour","heat.caption.one":"1 detected run, by weekday and start hour ({tz}). Captured runs the detector missed are not counted.","heat.caption.other":"{n} detected runs, by weekday and start hour ({tz}). Captured runs the detector missed are not counted.","heat.table_label":"Detected runs by weekday and start hour","heat.corner":"Weekday and hour","heat.cell.one":"{day} {from}–{to}: 1 run","heat.cell.other":"{day} {from}–{to}: {n} runs","heat.legend":"Runs in that hour","heat.none":"No detected runs yet, so there is nothing to plot. The heatmap fills in as PowerGuesser detects runs.","heat.unavailable":"The heatmap is unavailable until the evidence has been recomputed.","tab.label":"Sections","tab.review":"Review","tab.capture":"Capture","tab.devices":"Devices","tab.share":"Share","tab.training":"Training","nav.refresh_tab":"Refresh this view","nav.back_devices":"Back to devices","nav.back_compare":"Back to {name}","group.candidates":"Candidates","group.devices":"Devices","kind.switched":"Switched","kind.program":"Program","compare.kind_candidate":"Candidate","compare.kind_device":"Device","action.compare":"Compare with…","compare.title":"Compare {name} with…","compare.body":"Pick a candidate or a confirmed device.","compare.cta":"Show comparison","compare.cancel":"Cancel comparison","compare.none_selected":"Select one item to compare.","compare.empty":"Nothing else to compare with yet. Capture a new device on the Capture tab, or wait until PowerGuesser finds more candidates.","compare.heading":"Comparison","compare.change":"Change comparison…","compare.close":"Close comparison","compare.trace_heading":"Median power trace","compare.legend.one":"{side}: {name}, 1 run","compare.legend.other":"{side}: {name}, median of {n} runs","compare.band_note":"Band: 10th to 90th percentile of the runs (flat tint for A, hatched for B).","compare.no_band":"Too few runs for a band.","compare.no_trace":"No trace available.","compare.aligned":"Aligned at the switch-on step.","compare.chart_label":"Median traces of {a} and {b}, aligned at the switch-on step","compare.diff_heading":"Differences","compare.diff_note":"Difference is B minus A.","compare.col_metric":"Measure","compare.col_diff":"Difference","compare.runs_per_day":"Runs per day","compare.pattern_heading":"Pattern","compare.not_comparable":"not comparable","compare.step_note":"A switched device's step is its switch-on step, a program's is its plateau, so the two cannot be compared.","compare.state_none":"{name} has no evidence yet.","compare.state_pending":"Evidence for {name} is still being computed.","compare.state_failed":"Evidence for {name} is unavailable.","compare.error":"Could not load the comparison.","cap.heading":"Capture","cap.target.heading":"Capture target","cap.target.field":"Capture for","cap.target.choose":"Choose a target","cap.target.new":"New device…","cap.target.hint":"Choose the target before you preview or start, so it is not reported as its own twin.","cap.live.heading":"Live capture","cap.live.idle":"Switch the device on, press Start capture, and press Stop capture once it has switched off.","cap.start":"Start capture","cap.start_pending":"Starting…","cap.stop":"Stop capture","cap.stop_pending":"Stopping…","cap.cancel":"Cancel capture","cap.live.recording":"Recording since {time}. Press Stop capture after the device has switched off. It stops by itself after {min} min.","cap.live.target_for":"Capturing for {name}.","cap.live.settling":"Stopped. Settling the result takes 1 to 3 minutes.","cap.live.state.recording":"Recording","cap.live.state.resolving":"Settling","cap.live.state.done":"Settled","cap.live.state.failed":"Failed","cap.live.state.cancelled":"Cancelled","cap.live.state.interrupted":"Interrupted","cap.live.failed.no_off_edge":"No switch-off was found. The device may still have been running when the capture ended.","cap.live.failed.no_edge_pair":"No switch-on and switch-off pair was found.","cap.live.failed.timeout":"The capture ran out of time and stopped by itself.","cap.live.failed.restart":"Home Assistant restarted during the capture.","cap.live.failed.metered_or_flat":"The run is already covered by a metered device, so it leaves no step in the unexplained power.","cap.live.failed.generic":"The capture did not finish ({code}).","cap.live.busy_elsewhere":"A capture is already open. Stop or cancel it before starting another.","cap.live.none":"No capture yet. Start a live capture and its settled result appears here.","cap.err.invalid_window":"The end must be after the start.","cap.err.future_end":"The end is in the future.","cap.err.window_too_long":"The window is longer than {max_hours} hours.","cap.err.too_short_for_rate":"The window is shorter than {min_seconds} seconds, too short for this meter.","cap.err.interval_too_coarse":"This meter's sample interval is too coarse to detect steps.","cap.err.outside_buffer":"The window is outside the stored power data.","cap.err.across_gap":"The window or the 2 minutes around it contain missing power data.","cap.err.ambiguous_local_time":"That local time occurs twice because of a clock change. Choose a time outside the repeated hour.","cap.err.nonexistent_local_time":"That local time does not exist because of a clock change.","cap.err.name":"Enter a device name for the new device.","cap.err.target":"The target no longer exists. Choose another.","cap.err.store_full":"The capture store is full of teaching captures. Delete one first.","chart.empty":"No power data in this range. Choose another range, or move with Earlier and Later.","chart.residual_name":"Unexplained power","chart.residual_summary":"Unexplained power, {from} to {to}: {min} to {max} W.","chart.residual_gaps.one":"1 gap in the data.","chart.residual_gaps.other":"{n} gaps in the data.","chart.error":"Could not load the power data.","chart.loaded_at":"Loaded at {time}","chart.stale_buffer":"The newest sample is from {when}. PowerGuesser may not be receiving power data right now.","win.heading":"Select a past window","win.intro":"Mark the time the device ran. PowerGuesser snaps it to the real switch-on and switch-off steps.","win.range_label":"Time range","win.earlier":"Earlier","win.later":"Later","win.buffer_start":"The stored power data starts {when}.","win.loading_range":"Loading {range}…","win.arm":"Select window","win.disarm":"Stop selecting","win.armed_hint":"Drag across the chart to mark the window.","win.zoom_hint":"Select a point on the chart to zoom to 6 hours, then mark the window.","win.start":"Window start","win.end":"Window end","win.tz":"Times are in {tz}.","win.span":"Selected: {duration}","win.status_none":"No window selected.","win.status_set":"Window selected: {from} to {to}, {duration}. Adjust the handles or times, then preview.","win.too_short_drag":"That selection was too short. Drag a longer span.","win.handle_start":"Window start handle","win.handle_end":"Window end handle","win.clear":"Clear selection","win.preview":"Preview snapped window","win.preview_pending":"Previewing…","win.stale":"The window changed since the preview. Preview again before creating.","win.legend_draft":"Selected window","result.heading_preview":"Preview of the snapped window","result.heading_settled":"Latest capture","result.nothing_saved":"Nothing is saved until you create the capture.","result.stale_chip":"Out of date","result.resnap_chip":"Snap changed","result.resnap":"The snapped window changed while you were reviewing it. Check the new result, then create again.","result.verdict.clean":"Clean","result.verdict.contaminated":"Contaminated","result.verdict.ambiguous":"Ambiguous","result.verdict.none":"No pair found","result.verdict_text.clean":"One clear switch-on and switch-off pair. It can teach PowerGuesser.","result.verdict_text.contaminated":"It will not be used for teaching because of the points below.","result.verdict_text.ambiguous":"Two pairs fit about equally well, so it will not be used for teaching. Draw a narrower window around the run you mean.","result.flag.inside_edges":"Other steps happen inside the run.","result.flag.magnitude_mismatch":"The switch-on and switch-off sizes differ.","result.flag.timing_pm_1_sample":"The timing is uncertain by about one sample.","result.on":"Switched on","result.off":"Switched off","result.window_echo":"Chosen window: {from} to {to}","result.similar_heading":"Most similar","result.similar_none":"Nothing similar found.","result.twin":"Near twin","result.twin_text":"This looks the same as {name}. You can still create it.","result.earlier.one":"1 earlier run in the last {days} days looks like this.","result.earlier.other":"{n} earlier runs in the last {days} days look like this.","result.earlier_unavailable":"Earlier runs could not be counted.","result.teaching_yes":"Used for teaching.","result.teaching_no":"Not used for teaching.","result.target_gone":"The target of this capture no longer exists. Reassign it or delete it.","result.create":"Create capture","result.create_pending":"Creating…","result.create_none_hint":"Nothing to save: no pair was found.","result.created":"Saved. It now appears in Review as “{name}”.","result.open_review":"Open Review","result.delete":"Delete capture","result.reassign":"Reassign capture…","capdel.title":"Delete this capture?","capdel.body":"It is removed from PowerGuesser and no longer teaches it. Your power data is not changed.","capdel.cta":"Delete capture","capdel.cancel":"Keep capture","capdel.pending":"Deleting…","capre.title":"Reassign capture","capre.body":"Choose the target this capture should teach.","capre.cta":"Reassign capture","capre.cancel":"Keep assignment","capre.pending":"Reassigning…","toast.capture_created":"Capture saved for “{name}”.","toast.capture_deleted":"Capture deleted.","toast.capture_reassigned":"Capture reassigned to “{name}”.","dev.heading_count":"Devices ({n})","dev.note":"Confirmed devices with their validation and drift status. Pending updates can be accepted or discarded here, and candidates can be merged into a device.","dev.empty.heading":"No confirmed devices yet","dev.empty.body":"Confirm a candidate in Review and it appears here.","dev.error_heading":"Could not load devices","dev.detail_empty":"Select a device to see its details.","dev.chip.unvalidated":"Unvalidated","dev.chip.validated_session":"Validated (plug session)","dev.chip.validated_class":"Validated (peer plugs)","dev.chip.drift":"Drift detected","dev.row.error":"Energy error {pct} %","dev.row.no_figure":"No validation figure yet","dev.figure.validated":"Energy error {pct} % against real plug measurements","dev.figure.unvalidated":"Unvalidated: no validation has passed yet. Its estimates are provisional.","dev.val.heading":"Validation","dev.val.error":"Energy error","dev.val.basis.plug_session":"Measured in a plug session from {from} to {to}.","dev.val.basis.class_holdout":"Median of {peers} comparable plug devices (class {class}) over the latest 7-day holdout window.","dev.val.nde":"Normalised error (NDE)","dev.val.mae":"Mean absolute error","dev.val.baseline":"Baseline NDE (constant-power guess)","dev.val.events":"Plug events measured","dev.val.holdout":"Holdout window","dev.val.cutoff":"Trained up to","dev.val.unvalidated_heading":"Unvalidated","dev.val.unvalidated_body":"No plug measurement has confirmed this device yet, so its estimates are provisional.","dev.val.split":"Consistency check on the learning data: {pct} % energy difference. This is not measured accuracy.","val.excluded.one":"1 run excluded from learning. Validation figures are not affected.","val.excluded.other":"{n} runs excluded from learning. Validation figures are not affected.","drift.heading":"Drift","drift.none":"No drift detected.","drift.insufficient":"Not enough evidence to judge drift.","drift.since":"Since {date}","drift.reason.match_score_low":"Detections match the learned pattern less well than before.","drift.reason.edges_refused":"More steps than before are being refused.","drift.reason.validation_error_rising":"The error against real plug measurements is rising.","drift.reason.unknown":"Reason: {code}","report.heading":"Latest validation report","report.run_at":"Report from {when}","report.state.none":"No report","report.state.refused":"Refused","report.state.not_passed":"Measured, did not pass","report.state.passed":"Passed","report.none":"No validation report yet. Start one from the Training tab, or run the run_validation action in Home Assistant.","report.refused":"The latest validation run was refused: {reason}","report.reason.no_shadow_set":"there is no learned data set to validate yet. Run learning first.","report.reason.grid_mismatch":"the meter's sample interval changed since learning.","report.reason.event_types_mismatch":"the enabled event types changed since learning.","report.reason.insufficient_data":"there is not enough data: at least {min_usable_days} usable days and {min_covered_holdout_days} covered holdout days are needed.","report.reason.unknown":"reason code {code}.","report.not_passed":"Plug devices measured: {n}. None passed the bars, so every estimate stays unvalidated.","report.passed":"Plug devices measured: {n}, passed: {p}.","report.classes_passed":"Classes passing: {p} of {n}","report.sessions_passed":"Sessions passed: {p} of {n}","report.show":"Show report details","report.hide":"Hide report details","report.classes":"Classes","report.classes_none":"No class has a figure.","report.col.class":"Class","report.col.peers":"Peers","report.col.passing":"Passing","report.col.median":"Median error","report.col.max":"Largest error","report.col.result":"Result","report.col.device":"Device","report.col.window":"Window","report.col.error":"Energy error","report.result.pass":"Passed","report.result.fail":"Did not pass","report.session_reason.insufficient_data":"Not enough data","report.session_reason.model_error":"Model error","report.session_reason.unknown":"reason code {code}.","report.sessions":"Plug sessions","report.sessions_none":"No plug sessions.","report.thresholds":"Pass bars","report.th.max_device_error_pct":"Largest energy error for a device","report.th.min_events_pass":"Plug events needed to pass","report.th.min_events_figure":"Plug events needed for a figure","report.th.min_usable_days":"Usable days needed","report.th.min_covered_holdout_days":"Covered holdout days needed","report.th.class_min_passing":"Passing peers needed per class","report.th.class_max_median_pct":"Largest class median error","report.th.class_max_peer_pct":"Largest single peer error","report.holdout":"Holdout window","report.cutoff":"Trained up to","prop.heading":"Update available","prop.source.learning":"From a learning run","prop.source.capture":"From your captures","prop.source.merge":"From a merge","prop.source.unknown":"From another source ({code})","prop.intro":"PowerGuesser proposes new detection parameters for this device. Nothing changes until you accept. The device keeps its sensors, entity IDs and energy total.","prop.score":"Validation-day score","prop.active":"Active version","prop.proposed":"Proposed version","prop.change":"Change","prop.score_note":"Both versions were replayed on the validation days of the same learning run. This is a no-regression check, not measured accuracy.","prop.score_basis_unknown":"Score basis: {code}. This is a consistency check, not measured accuracy.","prop.ev.heading":"What this update is based on","prop.ev.proposed_at":"Proposed","prop.ev.captures":"Captured runs used","prop.ev.merged":"Merged from","prop.ev.added":"Runs added","prop.validation_note":"Validation against real plug measurements belongs to the active version and is not changed by this proposal.","prop.reversible":"The previous version is kept. Restore it with “Roll back…” in the device's parameter versions.","prop.discard_hint":"Discarding keeps the active version. A later learning run or capture can propose again.","prop.accept":"Accept update","prop.accept_pending":"Accepting…","prop.discard":"Discard update","prop.discard_pending":"Discarding…","chip.update_available":"Update available","toast.prop_accepted":"Update accepted for “{name}”.","toast.prop_discarded":"Update for “{name}” discarded.","banner.prop_stale":"This update changed or is no longer available because a newer one replaced it. Reload the device, then try again.","banner.prop_stale_action":"Reload device","toast.occ_dismissed":"Run from {when} dismissed.","toast.occ_dismissed_low":"Run from {when} dismissed. Runs are now below the recommended minimum, see the note under Recent runs.","toast.occ_restored":"Run restored.","banner.occ_stale":"This run is no longer listed because the evidence was recomputed. Reload to see the current runs.","banner.occ_stale_action":"Reload runs","action.merge_device":"Merge into device…","chip.merge_pending":"Merge pending","chip.merge_returned":"Merge not applied","mrg.dev.open":"Add a candidate…","mrg.dev.title":"Add candidates to {name}","mrg.dev.body":"PowerGuesser refits this device with the runs of the candidates you select and checks the result on held-out days. Nothing changes now: if the refit passes, it appears on this page as an update you can accept or discard. The selected candidates are hidden from Review while the merge is pending.","mrg.dev.field":"Candidates to add to this device","mrg.dev.none":"No candidate can be added right now. Only switched candidates that are visible in Review and not already pending a merge can be added.","mrg.dev.replace_note":"A merge is already pending for this device. Starting another one refits with all pending candidates and replaces the open proposal.","mrg.dev.cta":"Start merge","mrg.dev.cancel":"Cancel merge","mrg.dev.pending":"Starting merge…","mrg.cand.title":"Merge {name} into a device","mrg.cand.body":"PowerGuesser refits the device you pick with this candidate's runs and checks the result on held-out days. Nothing changes now: if the refit passes, it appears on the device as an update you can accept or discard. This candidate is hidden from Review while the merge is pending. To combine candidates with each other, use Merge candidates instead.","mrg.cand.field":"Device","mrg.cand.none":"No confirmed switched device is available. Confirm a candidate as a device first.","mrg.cand.none_selected":"Select a device.","mrg.cand.cta":"Start merge","mrg.cand.cancel":"Cancel merge","mrg.cand.pending":"Starting merge…","mrg.open_device":"Open device","toast.mrg_started":"Merge started. “{name}” is hidden from Review until the result is ready.","toast.mrg_started_device":"Merge of “{name}” into “{device}” started. Review the proposal on the device page.","banner.mrg_start_stale":"A candidate or this device changed while you were choosing. Reload, then try again.","mrg.review_note.one":"1 candidate is hidden while its merge into a device is pending. It returns here if the merge does not go ahead.","mrg.review_note.other":"{n} candidates are hidden while their merge into a device is pending. They return here if the merge does not go ahead.","mrg.pend.heading":"Merge in progress","mrg.pend.body":"PowerGuesser is refitting this device with the runs of the candidates below. This can take several minutes. Nothing about the device has changed. If the result passes the checks, it appears here as an update you can accept.","mrg.pend.list_label":"Candidates in this merge","mrg.pend.outcome_hint":"If a check fails, the candidates return to Review with the reason.","prop.intro_merge":"You asked to merge candidates into this device. PowerGuesser refitted it with their runs and proposes the result. Nothing changes until you accept. The candidates stay hidden from Review until then. The device keeps its sensors, entity IDs and energy total.","prop.score_note.merge_holdout":"Both versions were replayed on the same {days} held-out days, which the refit never saw. This is a no-regression check, not measured accuracy.","prop.mrg.heading":"What this merge changes","prop.mrg.runs.one":"1 run","prop.mrg.runs.other":"{n} runs","prop.mrg.range":"{first} to {last}","prop.mrg.dup":"Already counted","prop.mrg.kept":"Current runs still claimed","prop.mrg.kept_value":"{x} of {y}","prop.mrg.cutoff":"Fitted on data before","prop.mrg.cutoff_note":"The last {days} days were held out and never used to fit.","prop.mrg.checks":"This update was only proposed because it passed the quality gate, the comparison with the current version on the same days, and the check that the device's current runs are still matched.","prop.mrg.plug_notice":"The plug link may drop or change with this merge. Accepting ends the current plug validation session, as any new version does. Check the link afterwards.","prop.mrg.multimodal_notice":"The runs being added look like two different modes. Merging them may blur this device's model. Check the score change before you accept.","prop.mrg.undo_hint":"After you accept, you can undo this merge on this page while no newer version is active. The candidates then return to Review.","prop.mrg.discard_hint":"Discarding returns the candidates to Review with the reason. The device stays as it is.","toast.mrg_accepted":"Merge accepted for “{name}”.","toast.mrg_discarded":"Merge for “{name}” discarded. The candidates are back in Review.","mrg.undo.heading":"Last merge","mrg.undo.body":"Merged on {when}:","mrg.undo.body_nonames":"Merged on {when}.","mrg.undo.list_label":"Merged candidates","mrg.undo.hint":"Undoing restores the version from before the merge, removes the merged names from this device and returns the candidates to Review. Sensors, entity IDs and the energy total stay.","mrg.undo.open":"Undo merge…","mrg.undo.blocked":"Newer versions exist; roll back those first, then undo the merge.","mrg.undo.title":"Undo the merge into “{name}”?","mrg.undo.dialog_body":"This restores the parameter version from before the merge and removes the merged names from this device. The candidates return to Review. Nothing is deleted: versions, sensors, entity IDs, the energy total and the candidates' runs are kept. A later merge needs a new refit and a new proposal.","mrg.undo.cta":"Undo merge","mrg.undo.cancel":"Keep merge","mrg.undo.pending":"Undoing…","toast.mrg_undone":"Merge undone for “{name}”. The candidates are back in Review.","banner.mrg_undo_stale":"This merge can no longer be undone because the device changed. Reload the device to see its current state.","banner.mrg_undo_blocked":"Newer versions exist; roll back those first, then undo the merge.","dev.versions.heading":"Parameter versions","dev.versions.lead":"Each accepted update or merge is stored as a version. Rolling back restores an earlier version; the device keeps its sensors, entity IDs and energy total.","dev.versions.col.version":"Version","dev.versions.col.source":"Source","dev.versions.col.accepted":"Accepted","dev.versions.col.state":"State","dev.versions.source.confirm":"Confirmed","dev.versions.source.proposal":"Update","dev.versions.source.capture":"Capture","dev.versions.source.merge":"Merge","dev.versions.source.learning":"Learning run","dev.versions.source.other":"Other","dev.versions.state.active":"Active","dev.versions.state.merge_undone":"Merge undone","dev.versions.row":"Version {v}","dev.versions.rollback":"Roll back…","dev.versions.rollback_aria":"Roll back to version {v}","dev.versions.rollback_aria_active":"Version {v} is the active version","dev.versions.rollback_aria_merge_undone":"Version {v} is an undone merge and cannot be restored","dev.versions.only_one":"Only one version exists, so there is nothing to roll back to.","dev.versions.stale":"The versions changed elsewhere, so nothing was rolled back. Reload the device, then try again.","dev.rollback.title":"Roll back to version {v}?","dev.rollback.body":"The device keeps its sensors, entity IDs and energy total. Only the detection parameters change to those of version {v}.","dev.rollback.merge_note":"This also undoes an accepted merge and returns its candidates to Review.","dev.rollback.keep":"Keep current version","dev.rollback.cta":"Roll back","dev.rollback.pending":"Rolling back…","dev.toast.rolled_back":"Rolled back to version {v}.","dev.rename.open":"Rename…","dev.rename.title":"Rename device","dev.rename.stale":"This device changed elsewhere, so it was not renamed. Reload the device, then try again.","dev.toast.renamed":"Device renamed.","mrg.out.title":"Merge into “{device}” not applied","mrg.out.title_noname":"Merge not applied","mrg.out.scores":"Active {current}, refit {new}","mrg.out.reason.gate_failed":"The refit did not pass the quality gate. The device was not changed.","mrg.out.reason.ab_failed":"On the same held-out days the refit scored worse than the current version. The device was not changed.","mrg.out.reason.retention_failed":"The refit would have stopped matching too many of the device's current runs. The device was not changed.","mrg.out.reason.refit_error":"The refit failed with an error. The device was not changed. Try again later; the Home Assistant log has details.","mrg.out.reason.discarded":"You discarded the proposed merge. The device was not changed.","mrg.out.reason.target_gone":"The target device was retired, deleted or is no longer confirmed.","mrg.out.reason.run_dismissed":"A run used by this merge was dismissed, so the proposal was withdrawn. Merge again to refit without it.","mrg.out.reason.undone":"The merge into this device was undone. This candidate is back in Review.","mrg.out.reason.insufficient_data":"There was not enough data before and during the held-out days to check the refit. The device was not changed. Try again when more days are recorded.","mrg.out.reason.unknown":"Merge not applied ({code}). The device was not changed.","bkf.open":"Back-fill history…","bkf.card.heading":"Back-filled history","bkf.card.heading_job":"History back-fill","bkf.card.range":"Range","bkf.card.written":"Written","bkf.card.total":"Energy added","bkf.kwh":"{kwh} kWh","bkf.chip.stale":"Stale","bkf.chip.unverified":"Not verified","bkf.card.stale_note":"The device's parameters changed after this back-fill. Run it again to replace the range with what the current version would have counted.","bkf.card.unverified_note":"Writing this back-fill was interrupted. Remove it, then run it again.","bkf.card.entity_missing":"The device's energy sensor is missing, so this back-fill cannot be changed now. It stays recorded until the sensor returns.","bkf.card.rerun":"Run again…","bkf.card.remove":"Remove back-filled history…","bkf.card.ready":"A back-fill preview is ready: {kwh} kWh over {days} days.","bkf.card.review":"Review back-fill…","bkf.card.failed":"The back-fill preview failed. Try again; if it keeps failing, check the Home Assistant log.","bkf.card.cancelled":"The back-fill preview was cancelled.","bkf.card.retry":"Try again","bkf.progress.label":"Replaying detection over the buffer","bkf.progress.day":"Day {i} of {n}","bkf.progress.starting":"Starting…","bkf.job.cancel":"Cancel back-fill","bkf.job.cancelling":"Cancelling…","bkf.dlg.title":"Back-fill history for “{name}”","bkf.dlg.running_body":"PowerGuesser replays live detection over the buffered history, one day at a time. You can close this dialog; the preview keeps running and appears on the device.","bkf.dlg.total":"Energy to add","bkf.dlg.days":"Days covered","bkf.dlg.skipped":"Hours skipped (gaps)","bkf.dlg.range":"Range","bkf.dlg.coverage":"An hour gets a value only when at least {pct} % of its samples are present; other hours get no value, never zero.","bkf.dlg.validation":"Validation","bkf.dlg.estimate":"This device is not validated by a plug measurement. The back-filled energy is an estimate.","bkf.dlg.ack":"I understand that the back-filled energy is an estimate.","bkf.dlg.plug":"A plug already meters this load ({plugs}). Its power is subtracted before detection, so the back-fill can count less than the device used.","bkf.dlg.plug_parent":"The plug sits under a parent meter in the Energy dashboard. Check that the parent does not count this energy a second time.","bkf.dlg.dismissals":"Dismissals do not change this; it reflects what live detection would have counted.","bkf.dlg.replace":"Running back-fill again replaces this range. The live sensor and its energy counter do not change.","bkf.dlg.replace_existing":"Writing replaces the back-fill written on {when}.","bkf.dlg.days_show":"Show values per day ({n})","bkf.dlg.days_hide":"Hide values per day","bkf.dlg.col_date":"Day","bkf.dlg.col_kwh":"Energy (kWh)","bkf.dlg.col_coverage":"Coverage","bkf.dlg.col_gaps":"Gaps","bkf.dlg.no_data":"No data","bkf.dlg.gap_hours":"{n} h skipped","bkf.dlg.no_gaps":"None","bkf.dlg.empty":"No hour in the buffer has enough samples, so there is nothing to write.","bkf.dlg.close":"Close","bkf.dlg.write":"Write back-filled history","bkf.dlg.writing":"Writing…","bkf.rm.title":"Remove the back-filled history of “{name}”?","bkf.rm.body":"This removes {kwh} kWh of back-filled history from {from} to {to}. Live history, the sensor and its energy counter stay as they are.","bkf.rm.cancel":"Keep history","bkf.rm.cta":"Remove history","bkf.rm.pending":"Removing…","toast.bkf_written":"Back-filled history written for “{name}”.","toast.bkf_removed":"Back-filled history removed for “{name}”.","toast.bkf_cancelled":"Back-fill preview cancelled.","banner.bkf_stale":"The back-fill preview no longer matches the device. Run the back-fill again.","banner.bkf_remove_stale":"This back-fill changed. Reload the device to see its current state.","banner.bkf_reload":"Reload device","bkf.refused.busy":"Another PowerGuesser job is running. Try again when it has finished.","bkf.refused.not_confirmed":"Only a confirmed device can be back-filled.","bkf.refused.model_unavailable":"Live detection does not use this device's model right now (for example after a sample-interval change), so there is nothing to replay.","bkf.refused.entity_missing":"The device's energy sensor is missing.","bkf.refused.not_recorded":"The recorder does not record this device's energy sensor, so its history cannot be written.","bkf.refused.no_live_history":"The device has no recorded live hour of energy statistics yet. Wait until its first live hour is recorded, then try again.","bkf.refused.already_covered":"Live history already reaches back to the start of the buffered data, so there is nothing to back-fill.","bkf.refused.acknowledge_required":"Confirm that the back-filled energy is an estimate.","bkf.refused.preview_required":"Run the preview first; only a previewed result is written.","bkf.refused.nothing_to_write":"There is nothing to write: no hour has enough samples.","bkf.refused.unit_unsupported":"The energy sensor uses a unit PowerGuesser cannot convert.","bkf.refused.verify_failed":"The recorder did not confirm the change. Nothing more was written; check the Home Assistant log.","bkf.refused.worker_failed":"The replay failed. Try again; if it keeps failing, check the Home Assistant log.","bkf.refused.invalid_request":"The request was not valid.","share.heading":"Share a profile","share.intro":"This page shows exactly what a shareable profile file contains. You can save it on this device or, if you choose, upload it to the PowerGuesser project. Nothing is sent unless you turn on uploading further down this page.","share.included.heading":"What the file contains","share.included.sig":"Signatures and fingerprints of devices and candidates, with one category each","share.included.traces":"Power traces and captures, with times relative to the start of each run","share.included.validation":"Validation results","share.included.hour":"The local hour of day (0 to 23) at which each run started","share.included.phase":"For each device and candidate, the electrical phase (L1, L2 or L3) its load mostly sits on and how each of its power states splits across the three phases, when per-phase power is configured","share.included.window":"Only if you turn it on below: a window of whole-house and unexplained power","share.excluded":"Never in the file: names, entity IDs, location, time zone, dates, and your solar, grid or battery series.","share.consent.heading":"Power window","share.consent.label":"Include a window of whole-house and unexplained power, as means of at least 5 minutes","share.consent.body":"Off by default. When on, the file also contains one stretch of your whole-house power and the part PowerGuesser cannot explain, as means of at least 5 minutes with times relative to the start of the stretch. Daily patterns, such as when the house is empty or when the sun rises, can still be seen in the values. This setting is saved at once and makes the preview out of date.","share.consent.saving":"Saving…","toast.share_consent_on":"Power window turned on. Rebuild the preview to include it.","toast.share_consent_off":"Power window turned off. Rebuild the preview to update it.","share.cat.heading":"Categories","share.cat.body":"Each device and candidate in the file carries one category and nothing else that identifies it. Names are shown on this page only and are never in the file.","share.cat.summary":"{auto} suggested automatically, {user} set by you","share.cat.unknown.one":"1 entry has no category yet. Choose one below, or leave it as Unknown.","share.cat.unknown.other":"{n} entries have no category yet. Choose one below, or leave them as Unknown.","share.kind.device":"Device","share.kind.candidate":"Candidate","share.catsrc.llm":"Suggested automatically","share.catsrc.user":"Set by you","share.cat.select_aria":"Category for {name}","share.cat.confirm":"Confirm","share.cat.confirm_aria":"Confirm category {category} for {name}","share.cat.saving":"Saving…","toast.share_category":"Category for “{name}” set to {category}. Rebuild the preview to include it.","share.category.oven":"Oven","share.category.hob":"Hob","share.category.kettle":"Kettle","share.category.dryer":"Dryer","share.category.water_heater":"Water heater","share.category.dishwasher":"Dishwasher","share.category.washer":"Washing machine","share.category.ev_charger":"EV charger","share.category.heat_pump":"Heat pump","share.category.aircon":"Air conditioner","share.category.heater":"Heater","share.category.other_resistive":"Other resistive load","share.category.other_motor":"Other motor load","share.category.other":"Other","share.category.unknown":"Unknown","share.category.unrecognised":"Unrecognised ({code})","share.preview.heading":"File preview","share.preview.body":"Build the preview to see what the file contains, how large each part is and its SHA-256. It is built in the background at low priority.","share.build.cta":"Build preview","share.build.rebuild":"Rebuild preview","share.build.pending":"Building preview…","share.build.status":"Building the preview. This can take a while on small hardware.","share.build.done":"Preview ready.","toast.share_built":"Preview ready: {size}.","share.table.heading":"Contents","share.col.section":"Section","share.col.count":"Entries","share.col.size":"Size","share.sec.signatures":"Signatures and fingerprints","share.sec.traces":"Traces and captures","share.sec.validation":"Validation results","share.sec.window":"Power window","share.sec.unknown":"Other section ({id})","share.count.devices.one":"1 device","share.count.devices.other":"{n} devices","share.count.candidates.one":"1 candidate","share.count.candidates.other":"{n} candidates","share.count.runs.one":"1 run","share.count.runs.other":"{n} runs","share.count.results.one":"1 result","share.count.results.other":"{n} results","share.count.values.one":"1 value","share.count.values.other":"{n} values","share.size_note":"Section sizes are before compression.","share.hour_notice":"Each run in the file carries the local hour of day (0 to 23) at which it started, and each device and candidate carries how its runs spread over the 24 hours and the 7 weekdays. There are no dates, no weekday per run and no time zone. This time pattern helps the model learn when devices are used, and it makes the file easier to link to a household.","share.window_note":"The power window uses times relative to its own start. Daily patterns can still be read from the values.","share.total":"File size (compressed)","share.total_value":"{size} (limit {limit})","share.sha":"SHA-256","share.sha.copy":"Copy SHA-256","toast.share_sha_copied":"SHA-256 copied.","toast.share_sha_copy_failed":"Could not copy. The SHA-256 is selected; copy it manually.","share.stale.title":"Preview out of date","share.stale.consent":"The power window setting changed since this preview was built. Rebuild to see the file it would produce.","share.stale.category":"A category changed since this preview was built. Rebuild to see the file it would produce.","share.stale.data":"The profile changed since this preview was built. Rebuild to see the current file.","share.stale.expired":"This preview is no longer stored on this device. Rebuild to create it again.","share.stale.unknown":"This preview is out of date ({code}). Rebuild it.","share.stale.figures":"The figures above are from the last build.","share.dl.cta":"Download file","share.dl.pending":"Preparing download…","share.dl.note":"Saves {file} on this device. Downloading sends nothing.","share.dl.reason.none":"Build a preview first.","share.dl.reason.building":"Wait until the preview is built.","share.dl.reason.stale":"Rebuild the preview first.","toast.share_downloaded":"Download started: {file}","share.empty.heading":"Nothing to share yet","share.empty.body":"A profile needs at least one learned candidate or confirmed device. Run learning or confirm a candidate, then come back.","share.error.heading":"Could not load the share page","share.error.body":"The page could not be read from Home Assistant. Check the connection and try again.","share.forbidden.body":"Only administrators can share a profile.","banner.share_already_running":"Another PowerGuesser job is running. Try again when it has finished.","banner.share_too_large":"The profile is larger than the {limit} limit, so no file was built. Nothing was cut to make it fit.","banner.share_empty":"There is nothing to share yet.","banner.share_failed":"Building the preview failed ({code}). Try again; the Home Assistant log has details.","banner.share_corrupt":"The file did not match the preview and was not saved. Rebuild the preview.","banner.share_conflict":"A device or candidate changed while you were editing. Reload, then try again.","banner.share_reload":"Reload","share.priv.heading":"How your data is used","share.priv.lead":"Read this before you upload anything. It summarises what happens to the file; the full privacy document is linked below.","share.priv.controller.term":"Controller","share.priv.controller":"{name}, {address}. Contact: {mailbox}","share.priv.purpose.term":"Purpose","share.priv.purpose":"Improving how PowerGuesser detects household devices, including training models. Nothing else.","share.priv.data.term":"What is sent","share.priv.data":"The file shown in the preview above: signatures, traces and validation results, the local hour of day of each run, and how runs spread over the 24 hours and the 7 weekdays. It contains no names, dates or time zone. The time pattern makes the file easier to link to a household. If the power window is on, the file also contains that window. Each upload also carries, outside the file, a random sharing ID, the file's SHA-256 and the file format version.","share.priv.recipient.term":"Recipient","share.priv.recipient":"The PowerGuesser collection server at {host}, run by the controller. Files are stored privately and are never published raw.","share.priv.country.term":"Hosted in","share.priv.country":"{country} (European Union)","share.priv.conn.term":"Connection data","share.priv.conn":"The collection server application logs no IP addresses. The reverse proxy in front of it keeps IP addresses for at most 5 days to prevent abuse, then deletes them automatically.","share.priv.retention.term":"Retention","share.priv.retention":"Each file is deleted automatically 24 months after it was received. Models already trained from it are not affected.","share.priv.rights.term":"Your rights","share.priv.rights":"You can withdraw consent at any time on this page. You may ask the controller for information, and you may complain to a data protection authority.","share.priv.deletion.term":"Removal on request","share.priv.deletion":"Files cannot be deleted from this panel. You can ask for their removal by email to {mailbox}, quoting the first 8 characters of your sharing ID. Once consent is withdrawn this device no longer shows the ID, so note it before you withdraw if you may want that. Without a request, files are kept until they expire.","share.priv.basis.term":"Legal basis","share.priv.basis":"Your consent (Art. 6(1)(a) GDPR).","share.priv.link":"Read the full privacy document (opens in a new tab)","share.upload.heading":"Upload to the PowerGuesser project","share.upload.off.body":"Uploading is off. Nothing leaves this device unless you give consent below.","share.upload.dest":"Files are sent to {host} over HTTPS and nowhere else.","share.upload.scope.on":"The file includes the power window (turned on above).","share.upload.scope.off":"The file does not include the power window (turned off above).","share.upload.tick":"I am entitled to share this household's data, and other occupants are informed.","share.upload.consent.cta":"Give consent","share.upload.reconsent.cta":"Give consent again","share.upload.consent.reason":"Tick the box above first.","share.upload.saving":"Saving…","share.upload.withdraw.cta":"Withdraw consent","share.upload.withdraw.note":"Stops all uploads and removes your sharing ID from this device. Files already received are kept until they expire, unless you ask for their removal by email; note the first 8 characters of your sharing ID first if you may want that.","share.upload.renew.title":"Uploads are paused","share.upload.renew.body":"What you agreed to no longer matches what would be sent. Nothing is sent until you consent again.","share.upload.renew.endpoint":"The collection server address changed. It is now {host}.","share.upload.renew.schema":"The file format changed.","share.upload.renew.text":"The data-use text changed. Read it above.","share.upload.renew.scope_on":"The power window setting changed. Files would now include the power window.","share.upload.renew.scope_off":"The power window setting changed. Files would no longer include the power window.","share.upload.renew.unknown":"Something about the upload changed ({code}).","share.consent.upload_note":"If uploading is on, changing this setting pauses uploads until you give consent again.","toast.share_consent_on_paused":"Power window turned on. Uploads are paused until you give consent again.","toast.share_consent_off_paused":"Power window turned off. Uploads are paused until you give consent again.","toast.upload_consented":"Consent saved. Uploading is on. Nothing has been sent yet.","toast.upload_withdrawn":"Consent withdrawn. No further uploads will be made. Files already received stay stored until they expire.","banner.upload_consent_mismatch":"The consent text on this page is out of date, so no consent was saved. Reload the panel, read the text and give consent again.","share.upload.now.cta":"Upload profile now","share.upload.now.pending":"Uploading…","share.upload.now.note":"Sends the file from the preview above to {host}. Its SHA-256 starts with {sha}.","share.upload.now.status":"Sending the file to {host}.","share.upload.reason.empty":"There is nothing to upload yet.","share.upload.reason.same":"This exact file is already uploaded. Upload again after the profile changes.","share.upload.schedule.label":"Upload automatically every week","share.upload.schedule.body":"Off by default. When on, PowerGuesser builds the file in the background once a week, at a fixed time that was chosen at random when you gave consent, and uploads it only if it changed since the last upload. A failed upload is tried again after 24 hours. After three failed attempts in a row, Home Assistant shows a message under Repairs. You can turn this off at any time.","toast.upload_schedule_on":"Weekly upload turned on. The next upload is planned for {when}.","toast.upload_schedule_off":"Weekly upload turned off. No upload is planned.","share.upload.status.heading":"Status","share.upload.status.state.term":"Uploading","share.upload.status.state.on":"On","share.upload.status.state.paused":"Paused until you give consent again","share.upload.status.attempt.term":"Last attempt","share.upload.status.attempt":"{when}: {outcome}","share.upload.status.never":"No upload yet","share.upload.status.last.term":"Last upload","share.upload.status.next.term":"Next upload","share.upload.status.next.none":"Not scheduled","share.upload.status.next.paused":"Paused","share.upload.status.failures.term":"Failed attempts in a row","share.upload.status.given.term":"Consent given","share.upload.status.scope.term":"Scope","share.upload.status.scope.on":"With the power window","share.upload.status.scope.off":"Without the power window","share.upload.status.host.term":"Collection server","share.upload.status.id.term":"Sharing ID (first 8 characters)","share.upload.status.id.hint":"Quote these 8 characters to ask for removal of your files by email.","share.upload.outcome.ok":"Uploaded","share.upload.outcome.skipped_unchanged":"Skipped, nothing changed since the last upload","share.upload.outcome.failed":"Failed ({code})","share.upload.outcome.deferred":"Collection server busy, will retry","share.upload.outcome.deferred_manual":"Collection server busy, try again later","share.upload.outcome.unknown":"Unknown result ({code})","toast.upload_done":"Uploaded {size} to {host}.","toast.upload_deferred":"The collection server is busy. Nothing was uploaded. Try again later.","banner.upload_failed":"The upload failed ({code}). Nothing was changed on this device. Try again; the Home Assistant log has details.","banner.upload_rejected":"The collection server did not accept the file ({code}). Nothing was stored. The Home Assistant log has details.","banner.upload_stale":"The preview changed before it could be uploaded, so nothing was sent. Rebuild the preview and try again.","banner.upload_not_allowed":"Nothing was sent: your upload consent changed. See the upload card for what to do.","banner.upload_busy":"An upload is already running. Try again when it has finished.","training.heading":"Training","training.lead":"A run sends summaries of your power data to the LLM endpoint you set up and proposes devices for you to review. Starting here runs the same checks as the Learn devices button.","training.row.status":"Status","training.row.next":"Next scheduled run","training.row.month_in":"Input tokens this month","training.row.month_out":"Output tokens this month","training.row.stage":"Stage","training.row.elapsed":"Elapsed","training.row.run_in":"Input tokens, this run","training.row.run_out":"Output tokens, this run","training.status.idle":"Idle","training.status.busy":"Busy","training.status.cancelling":"Cancelling…","training.stage.prepare":"Preparing data","training.stage.ask":"Asking the model, round {n}","training.stage.check":"Checking results","training.stage.save":"Saving candidates","training.stage.final":"Final check","training.val.of":"{used} of {cap}","training.next.off":"Schedule is off","training.start.cta":"Start training","training.start.pending":"Starting…","training.cancel.cta":"Cancel run","training.cancel.pending":"Cancelling…","training.reason.busy":"Wait until the other job has finished.","training.refused.no_endpoint":"No LLM endpoint is set up, so nothing was started. Set one up in the LLM endpoint card below.","training.refused.no_consent":"Sending data to the LLM endpoint has not been confirmed yet, so nothing was started. Grant consent in the LLM endpoint card below.","training.refused.insufficient_data.one":"There is not enough history yet. About {n} more day of data is needed.","training.refused.insufficient_data.other":"There is not enough history yet. About {n} more days of data are needed.","training.refused.already_running":"Another job is running, so nothing was started. Try again when it has finished.","training.refused.cap_reached":"The monthly token or cost limit is already reached, so nothing was started. The limits reset at the start of next month, or you can raise them in the limits card below.","training.refused.interval_assumed":"The sample interval of your power meters has not been measured yet, so nothing was started. This normally takes a few minutes after setup; if it does not change, check the Effective sample interval sensor.","training.refused.unknown":"The run could not be started ({code}). Nothing was changed.","training.action.llm":"Open LLM settings","training.action.consent":"Review and grant consent","training.action.budget":"Open limits","training.busy.backfill":"Back-fill is running. Start is available when it has finished.","training.busy.bundle":"A share file is being built. Start is available when it has finished.","training.busy.validation":"Validation is running. Start is available when it has finished.","training.busy.refit":"Refit is running. Start is available when it has finished.","training.busy.rescore":"Rescoring is running. Start is available when it has finished.","training.busy.evidence":"Evidence is being updated. Start is available when it has finished.","training.busy.unknown":"Another job is running. Start is available when it has finished.","training.cancel.title":"Cancel this training run?","training.cancel.body":"The run stops now and candidates that are not saved yet are discarded. Requests already sent still count against your token and cost limits, as an estimate. Nothing else is changed.","training.cancel.keep":"Keep running","training.cancel.error":"The run could not be cancelled. Try again. ({code})","training.toast.cancelled":"Run cancelled.","training.toast.cancel_requested":"Cancel requested. The run stops as soon as it starts.","training.toast.nothing_to_cancel":"No run was going.","training.toast.run_ended":"The run ended: {outcome}.","training.last.heading":"Last run","training.last.empty":"No run yet. Runs started here, with the Learn devices button or by the schedule appear here.","training.last.candidates":"Candidates found","training.last.note.failed":"The Home Assistant log has details.","training.last.note.capped":"A token or cost limit stopped this run. Limits can be raised in the limits card below.","training.last.note.cancelled":"You cancelled this run. Requests already sent are counted as an estimate.","training.last.note.interrupted":"Home Assistant stopped or restarted during this run.","training.history.heading":"Run history","training.history.error":"The run history could not be loaded.","training.history.note":"~ marks an estimate. Cost uses your own prices, in your own unit.","training.col.started":"Started","training.col.duration":"Duration","training.col.trigger":"Trigger","training.col.outcome":"Outcome","training.col.candidates":"Candidates","training.col.tokens":"Tokens","training.col.cost":"Cost","training.col.cost_aria":"Cost in your price unit","training.when.title":"Started {start}, ended {end}","training.when.title_open":"Started {start}","training.tokens.title":"Input {in}, output {out}","training.tokens.title_est":"Estimated. Input {in}, output {out}","training.cost.title":"Cost in your price unit","training.cost.title_est":"Estimated cost in your price unit","training.cost.unset":"Set both prices to see the cost.","training.trigger.schedule":"Scheduled","training.trigger.button":"Button","training.trigger.service":"Service","training.trigger.panel":"Panel","training.outcome.success":"Succeeded","training.outcome.failed":"Failed","training.outcome.capped":"Cap reached","training.outcome.cancelled":"Cancelled","training.outcome.interrupted":"Interrupted","training.validation.heading":"Validation","training.validation.lead":"Checks the learned devices against held-out days and your plug sessions. It sends nothing to the LLM.","training.validation.none":"No validation report yet. Run validation to create one.","training.validation.run":"Run validation","training.validation.pending":"Starting…","training.validation.open":"Open the full report","training.validation.chip.failed":"Run failed","training.validation.failed":"The last validation run failed ({code}). The report from {when} was kept.","training.validation.failed_nokeep":"The last validation run failed ({code}). There is no earlier report.","training.validation.read_error":"The validation report could not be loaded.","training.toast.validation_done":"Validation finished.","training.error.heading":"Training could not be loaded","training.forbidden.body":"Only administrators can start or follow training runs.","settings.heading":"Settings","settings.error.heading":"Settings could not be loaded","settings.discard":"Discard changes","settings.save.pending":"Saving…","settings.stale":"Another session changed these settings, so nothing was saved. Your entries stay on screen until you reload this section.","settings.stale.action":"Reload section","settings.stale_key":"The API key field was cleared. Enter the key again after reloading.","settings.refused.invalid_request":"These values could not be saved. Check the fields and try again.","settings.refused.unknown":"Saving failed ({code}). Nothing was changed. Try again; if it keeps failing, check the Home Assistant log.","settings.toast.options_saved":"Options saved.","settings.options.heading":"Learning options","settings.options.names":"Include device names in the prompt","settings.options.names.desc":"Names and areas of metered plugs and your capture labels are sent to the endpoint to improve candidate labels.","settings.options.guard":"Truncation guard","settings.options.guard.desc":"Stops the run and notifies you if the endpoint reports implausibly few prompt tokens for the amount of data.","settings.options.validate":"Validate after each learning run","settings.options.validate.desc":"Runs the local validation on held-out days after every successful run. It sends nothing to the endpoint.","settings.options.cta":"Save options","settings.err.number":"Enter a number.","settings.err.range":"Enter a value from {min} to {max}.","settings.err.time":"Enter a valid time.","settings.err.choice":"Choose one of the listed values.","settings.range":"Allowed: {min} to {max}","settings.refused.value_out_of_range":"Enter a value inside the allowed range.","settings.refused.cost_limit_needs_prices":"A monthly cost limit needs both token prices. Set both prices or clear the limit.","settings.refused.max_tokens_above_run_cap":"The per-call maximum cannot be higher than the output token cap per run. Lower the per-call maximum or raise the run cap.","settings.toast.budget_saved":"Limits saved.","settings.budget.heading":"Token and cost limits","settings.budget.lead":"Limits apply to each learning run and to each calendar month. Reasoning models spend hidden tokens inside the per-call maximum; if a run fails with a cut-off answer, raise it.","settings.budget.group.run":"Per call and per run","settings.budget.group.month":"Per month","settings.budget.group.price":"Prices and cost limit (optional)","settings.budget.max_call":"Maximum completion tokens per call","settings.budget.run_in":"Input token cap per run","settings.budget.run_out":"Output token cap per run","settings.budget.month_in":"Input token cap per month","settings.budget.month_out":"Output token cap per month","settings.budget.price_in":"Input token price per 1 million","settings.budget.price_out":"Output token price per 1 million","settings.budget.limit":"Monthly cost limit","settings.budget.price.hint":"In your own price unit. Leave empty to leave the price unset.","settings.budget.limit.hint":"Needs both prices. Leave empty for no cost limit.","settings.budget.cta":"Save limits","settings.schedule.heading":"Schedule","settings.schedule.lead":"Starts a learning run by itself. The token and cost limits still apply.","settings.schedule.mode":"Automatic learning","settings.schedule.off":"Off","settings.schedule.weekly":"Weekly","settings.schedule.weekday":"Weekday","settings.schedule.time":"Time","settings.schedule.when_hint":"Used when the schedule is weekly.","settings.schedule.tz_hint":"Used when the schedule is weekly, in the Home Assistant time zone ({tz}).","settings.schedule.cta":"Save schedule","settings.toast.schedule_saved":"Schedule saved.","settings.llm.heading":"LLM endpoint","settings.llm.lead":"Learning asks an endpoint that speaks the OpenAI API to propose devices. Day-to-day detection stays local. Saving runs a short test with a fixed prompt and sends no household data.","settings.llm.row.endpoint":"Saved endpoint","settings.llm.row.tested":"Last successful test","settings.llm.none":"Not set up","settings.llm.untested":"Not tested yet","settings.llm.model_mismatch":"The endpoint answered as {model}, not as the model you set.","settings.llm.base_url":"Base URL","settings.llm.base_url.hint":"The address from your provider's documentation, without chat/completions at the end. If it names no version such as v1beta, /v1 is added. Leave empty to turn learning off.","settings.llm.model":"Model","settings.llm.model.hint":"The model id the endpoint expects.","settings.llm.key":"API key","settings.llm.key.set":"Key set","settings.llm.key.not_set":"No key set","settings.llm.key.hint":"Stored as a secret and never shown again. Leave the field empty to keep the stored key.","settings.llm.clear_key":"Remove the stored API key","settings.llm.clear_key.hint":"A key typed above is still used.","settings.llm.cta":"Save and test","settings.llm.pending":"Testing…","settings.llm.testing":"Testing the endpoint. This can take a few minutes.","settings.toast.llm_saved":"Endpoint saved and tested.","settings.llm.cta_remove":"Remove endpoint","settings.llm.pending_remove":"Removing…","settings.llm.remove_notice":"Saving with an empty address removes the endpoint, the model and the stored API key, and with them the consent given for this endpoint.","settings.llm.retype_key":"The API key field was cleared for safety. Enter the key again before testing again.","settings.toast.llm_removed":"Endpoint removed.","settings.refused.invalid_url":"Enter an http or https address without user name, password, query or fragment.","settings.refused.model_required":"Enter the model id.","settings.refused.invalid_auth":"The endpoint rejected the API key. Nothing was saved. Enter a valid key and test again.","settings.refused.cannot_connect":"The endpoint could not be reached. Nothing was saved. Check the address and that the endpoint is running, then try again.","settings.refused.model_unusable":"The model did not return valid structured output with any supported method. Nothing was saved. Check the model id or choose a model that supports structured output, then test again.","settings.refused.already_running":"A test of these endpoint settings is already running. Wait for it to finish, then try again.","settings.llm.job_conflict":"The endpoint settings were changed elsewhere while the test ran, so nothing was saved. Your entries stay on screen until you reload this section.","settings.llm.consent_again_origin":"A different scheme, host or port asks for your consent again before the next learning run.","settings.toast.consent_granted":"Consent granted.","settings.options.consent_again":"Saving this asks for your consent again before the next learning run.","settings.consent.heading":"Consent to send data","settings.consent.none":"Set up and test an endpoint first. Consent is asked for the endpoint you save.","settings.consent.chip.needed":"Not granted","settings.consent.chip.granted":"Granted","settings.consent.lead":"Learning sends summaries of your household power data to this endpoint:","settings.consent.granted":"Consent is granted for this endpoint and this device-names setting.","settings.consent.row.endpoint":"Endpoint","settings.consent.row.location":"Location","settings.consent.local":"Local network","settings.consent.remote":"Remote","settings.consent.row.transport":"Transport","settings.consent.https":"https","settings.consent.http":"http, unencrypted","settings.consent.row.model":"Model","settings.consent.row.names":"Device names","settings.consent.names_in":"Included","settings.consent.names_out":"Not included","settings.consent.row.size":"First request","settings.consent.size":"About {bytes} bytes, up to about {tokens} tokens (estimate)","settings.consent.sent.1":"Statistics per group of similar power steps: step size, duration, hour-of-day and weekday counts, energy share.","settings.consent.sent.2":"Reference sessions of devices that already have their own power meter.","settings.consent.sent.3":"For each capture you made: step size, duration, energy, hour of day and weekday. Your capture label only when device names are included.","settings.consent.sent.4":"In refinement rounds: how well each proposed device explained the training period.","settings.consent.not_sent":"No raw readings, no timestamps, no entity ids.","settings.consent.masked":"A learning run may include a masked validation pass: the same kind of summaries, used only to measure accuracy on this installation.","settings.consent.provider":"The provider may keep requests according to its own terms.","settings.consent.ask_again":"Changing the endpoint scheme, host or port, or the device-names setting, asks again.","settings.consent.grant":"Grant consent","settings.consent.pending":"Granting…","settings.consent.dirty_reason":"Save or discard your changes to the endpoint first, so the consent matches the saved endpoint.","settings.consent.refused.endpoint_changed":"The endpoint or the device-names setting changed. The details above are updated; check them and grant again.","settings.refused.endpoint_changed":"The endpoint or the device-names setting changed. The details above are updated; check them and grant again.","settings.choices.truncated":"The list is cut off; not every sensor is shown. To use another one, choose Other sensor and enter its entity ID.","settings.choices.other":"Other sensor (enter its entity ID)","settings.choices.entity_id":"Entity ID","settings.choices.entity_id.hint":"The entity ID of a power sensor that is not in the list.","settings.err.entity_id":"Enter an entity ID.","settings.refused.not_power_sensor":"This is not a power sensor. Enter the entity ID of a sensor with the device class power, or choose one from the list.","settings.refused.duplicate_phase":"The same sensor is mapped to more than one phase. Choose a different sensor for each phase, or set the extra ones to Not mapped.","settings.refused.phase_self_reference":"PowerGuesser's own sensors cannot be used as phase power. Choose a sensor that measures a grid phase instead.","settings.refused.phase_is_source":"This sensor is already an Energy dashboard source or metered device. Choose a sensor that measures a single grid phase instead.","settings.phases.heading":"Phase power","settings.phases.lead":"If your meter reports active power for single grid phases, map one to three of them to record per-phase data. Total power stays the basis for gross and remainder power either way.","settings.phases.l1":"Phase L1 power","settings.phases.l2":"Phase L2 power","settings.phases.l3":"Phase L3 power","settings.phases.none":"Not mapped","settings.phases.not_in_list":"{id} (not in the list)","settings.phases.list_hint":"Only power sensors are listed.","settings.phases.grid_sensors":"Power sensors on your grid meter's device: {sensors}","settings.phases.grid_sensors_none":"Power sensors on your grid meter's device: none found","settings.phases.invert":"Invert phase sign","settings.phases.invert.desc":"Turn on when the phase sensors report the opposite sign of grid power.","settings.phases.check.title":"Phase check","settings.phases.check.ok":"The mapped phases add up to {phase} W; grid power reads {grid} W.","settings.phases.check.inverted":"The mapped phases add up to {phase} W while grid power reads {grid} W. This looks like the opposite sign; consider turning on Invert phase sign.","settings.phases.check.mismatch":"The mapped phases add up to {phase} W while grid power reads {grid} W. A mismatch is expected right after a load change or when only some phases are mapped. You can save either way.","settings.phases.check.skipped":"No comparison yet. It needs at least one mapped phase and a current grid reading.","settings.phases.check.checking":"Checking…","settings.phases.check.error":"The check could not be run ({code}). You can still save.","settings.phases.check.again":"Check again","settings.phases.clear_notice":"Saving with no phase mapped removes the phase mapping and the invert setting.","settings.phases.cta":"Save phases","settings.toast.phases_saved":"Phase mapping saved.","settings.sessions.heading":"Plug sessions","settings.sessions.lead":"A plug session uses the power sensor of a smart plug as a reference measurement for one candidate or device.","settings.sessions.active.heading":"Running sessions","settings.sessions.active.empty":"No session is running.","settings.sessions.started":"Started {when}","settings.sessions.ends":"Planned end {when}","settings.sessions.target_gone":"A target that no longer exists","settings.sessions.start.heading":"Start a session","settings.sessions.plug":"Plug power sensor","settings.sessions.target":"Measured for","settings.sessions.group.candidates":"Candidates","settings.sessions.group.devices":"Confirmed devices","settings.sessions.pick":"Choose…","settings.sessions.end_at":"Planned end (optional)","settings.sessions.end.hint":"Date and time in the Home Assistant time zone ({tz}). Leave empty to end the session by hand.","settings.sessions.cta":"Start session","settings.sessions.cta.pending":"Starting…","settings.sessions.reason_pick":"Choose a plug sensor and a target first.","settings.toast.session_started":"Session started.","settings.refused.plug_self_reference":"PowerGuesser's own sensors cannot be used as a plug. Choose the power sensor of a smart plug instead.","settings.refused.plug_is_source":"This sensor is already an Energy dashboard source or metered device, so it would be subtracted twice. Choose the power sensor of a different plug.","settings.refused.plug_in_session":"This plug is already used by a running session. End that session first.","settings.refused.target_gone":"That no longer targets anything. Choose again.","settings.refused.end_date_past":"The planned end must be in the future. Choose a later date and time, or leave it empty.","settings.sessions.end":"End session","settings.sessions.end.pending":"Ending…","settings.sessions.end_aria":"End the session for {target}","settings.sessions.history.heading":"Earlier sessions","settings.sessions.history.empty":"No earlier sessions.","settings.sessions.range":"{start} to {end}","settings.sessions.truncated":"Only the most recent sessions are shown.","settings.sessions.reason.user":"Ended by you","settings.sessions.reason.end_date":"Planned end reached","settings.sessions.reason.plug_metered":"Plug became a power source","settings.sessions.reason.other":"Ended","settings.sessions.end_gone":"This session had already ended, so the list was reloaded.","settings.toast.session_ended":"Session ended."};var Li={"app.title":"PowerGuesser","nav.menu":"Seitenleiste öffnen","nav.back":"Zurück zu den Kandidaten","nav.refresh":"Kandidaten aktualisieren","common.na":"n. v.","common.loading":"Wird geladen","list.heading_count":"Kandidaten ({n})","list.note":"Sortiert nach dem Anteil der unerklärten Energie, den sie erklären. Die Werte sind lokale Konsistenzprüfungen, keine gemessene Genauigkeit.","list.truncated":"{shown} von {total} Kandidaten angezeigt.","candidate.unnamed":"Unbenannter Kandidat","row.share":"{pct} % der Restenergie","row.examples.one":"1 erfasstes Beispiel","row.examples.other":"{n} erfasste Beispiele","row.runs.one":"1 Lauf","row.runs.other":"{n} Läufe","chip.preview":"Vorschau","chip.capture":"Aus Erfassungen","chip.overlaps":"Überschneidet sich mit {device}","chip.overlaps_unknown":"Überschneidet sich mit einem bestätigten Gerät","chip.resembles":"Ähnelt {device}","chip.resembles_unknown":"Ähnelt einem bestätigten Gerät","chip.resembles_overlaps":"Ähnelt {device} und überschneidet sich damit","chip.resembles_overlaps_unknown":"Ähnelt einem bestätigten Gerät und überschneidet sich damit","chip.similar_dismissed":"Ähnlich zu einem verworfenen Kandidaten","chip.merged":"{n} zusammengeführt","chip.plug_session":"Steckdosen-Sitzung aktiv","resembles.col_this":"Dieser Kandidat","resembles.col_device_unknown":"Bestätigtes Gerät","resembles.table_label":"Typischer Sprung und typische Dauer dieses Kandidaten und von {device}","resembles.device_generic":"einem bestätigten Gerät","resembles.compare":"Mit {device} vergleichen","resembles.compare_unknown":"Mit dem bestätigten Gerät vergleichen","resembles.merge":"In {device} zusammenführen…","resembles.merge_unknown":"In das bestätigte Gerät zusammenführen…","resembles.note":"Zusammengeführt wird nur nach ausdrücklicher Bestätigung.","detail.empty":"Kandidaten auswählen, um die Belege zu sehen.","detail.share_validated":"Erklärt {train} % der Restenergie (Training {train} %, Validierung {val} %)","detail.share_preview":"Erklärt {train} % der Restenergie","detail.examples.one":"Basiert auf 1 erfasstem Beispiel","detail.examples.other":"Basiert auf {n} erfassten Beispielen","detail.preview_note":"Vorschau, noch nicht validiert: basiert auf weniger als 21 Tagen Daten. Die Schätzungen sind vorläufig.","action.confirm":"Als Gerät bestätigen","action.rename":"Kandidat umbenennen","action.merge":"Kandidaten zusammenführen…","action.dismiss":"Kandidat verwerfen","evidence.heading":"Belege","evidence.caveat":"Heuristiken, keine Genauigkeit","evidence.pending":"Die Belege werden im Hintergrund berechnet. In einigen Minuten erneut prüfen.","evidence.pending_action":"Erneut prüfen","evidence.failed":"Belege nicht verfügbar, neuer Versuch beim nächsten Lernlauf.","evidence.recomputing":"Verworfene Läufe sind aus Läufen, Zählungen und Heatmap bereits ausgeschlossen. Die gespeicherten Werte werden nach einem Verwerfen oder Wiederherstellen im Hintergrund aktualisiert; einige Werte ändern sich erst danach.","ov.runs":"Läufe","ov.captured":"Erfasst","ov.first":"Erster Lauf","ov.last":"Letzter Lauf","ov.observed":"Beobachtete Tage","ov.observed_value":"{observed} von {days}","ov.tz":"Zeitzone","runs.heading":"Letzte Läufe, neueste zuerst","runs.none":"Noch keine Läufe","runs.col.when":"Zeitpunkt","runs.col.duration":"Dauer","runs.col.step":"Sprung","runs.col.energy":"Energie","runs.col.source":"Quelle","runs.source.detected":"Erkannt","runs.source.captured":"Erfasst","runs.source.captured_unmatched":"Erfasst, von der Erkennung nicht gefunden","runs.more":"…und {n} weitere","runs.show_all":"Alle {n} anzeigen","runs.show_less":"Weniger anzeigen","runs.col.action":"Aktion","runs.all_dismissed":"Alle Läufe sind verworfen. Unter „Verworfen“ wiederherstellen, um sie wieder zu verwenden.","rhythm.heading":"Rhythmus","rhythm.too_few":"Noch zu wenige Läufe ({n} von {min} nötig)","rhythm.freq":"Häufigkeit","rhythm.freq_value":"etwa {perDay} pro Tag ({perWeek} pro Woche)","rhythm.tod":"Tageszeit","rhythm.tod_range":"meist {from}–{to}","rhythm.tod_none":"keine feste Tageszeit","rhythm.weekdays":"Wochentage","rhythm.weekdays_top":"meist {days}","rhythm.weekdays_flat":"über die Woche verteilt","rhythm.gap":"Typischer Abstand","rhythm.basis":"Aus {n} Läufen über {d} beobachtete Tage","profile.heading":"Profil","profile.step":"Typischer Sprung","profile.duration":"Typische Dauer","profile.per_run":"Energie pro Lauf","profile.per_day":"Energie pro Tag","profile.phase":"Phase","hints.heading":"Hinweise (Heuristik)","hints.none":"Keine ausgelöst","hint.few_runs":"Wenige Läufe ({n})","hint.wide_step_spread":"Sprunghöhe schwankt stark","hint.short_coverage":"Kurze Abdeckung ({d} beobachtete Tage)","hint.unknown":"Weiterer Hinweis ({code})","confirm.title":"Gerät bestätigen","confirm.body":"Beim Bestätigen entsteht ein Gerät mit Leistungs- und Energiesensoren, die PowerGuesser lokal schätzt.","confirm.field":"Gerätename","confirm.warn_preview":"Nicht validiert: Dieser Kandidat basiert auf weniger als 21 Tagen Daten. Seine Schätzungen sind vorläufig.","confirm.warn_gate":"Vorschau aus Erfassungen: {runs}; zum Bestätigen sind mindestens {required} nötig, oder „Trotzdem bestätigen“ ankreuzen.","runs_captured.one":"1 erfasster Lauf","runs_captured.other":"{n} erfasste Läufe","confirm.anyway":"Trotzdem bestätigen","confirm.cta":"Gerät bestätigen","confirm.cancel":"Bestätigung abbrechen","confirm.pending":"Wird bestätigt…","rename.title":"Kandidat umbenennen","rename.field":"Name","rename.first_seen":"Zuerst erkannt als: {label}","rename.cta":"Name speichern","rename.cancel":"Umbenennen abbrechen","rename.pending":"Name wird gespeichert…","name.invalid":"Einen Namen mit 1 bis 64 Zeichen ohne Steuerzeichen eingeben.","merge.title":"In {name} zusammenführen","merge.body":"Die ausgewählten Kandidaten werden in diesen zusammengeführt. Sie erscheinen nicht mehr in der Liste, und spätere Lernläufe ordnen sie diesem Kandidaten zu. Die gezeigten Anteile und Werte aktualisieren sich beim nächsten Lernlauf.","merge.field":"Kandidaten, die hier hinein zusammengeführt werden","merge.none_selected":"Mindestens einen Kandidaten auswählen.","merge.cta":"Kandidaten zusammenführen","merge.cancel":"Zusammenführen abbrechen","merge.pending":"Wird zusammengeführt…","dismiss.title":"{name} verwerfen?","dismiss.body":"Er verschwindet aus dieser Liste und kann hier nicht wiederhergestellt werden.","dismiss.cta":"Kandidat verwerfen","dismiss.cancel":"Kandidat behalten","dismiss.pending":"Wird verworfen…","occ.dismiss":"Lauf verwerfen","occ.dismiss_aria":"Lauf vom {when} verwerfen","occ.dismiss_pending":"Wird verworfen…","occ.undo":"Rückgängig","occ.restore":"Lauf wiederherstellen","occ.restore_aria":"Lauf vom {when} wiederherstellen","occ.restore_pending":"Wird wiederhergestellt…","occ.section":"Verworfen ({n})","occ.list_label":"Verworfene Läufe ({n})","occ.global_note":"Verworfene Läufe werden für alle Kandidaten und Geräte von Lernen, Neuanpassungen und LLM-Beispielen ausgeschlossen, nicht nur für diesen. Sie bleiben im Puffer, und Validierungswerte ändern sich nicht.","occ.from_here":"Hier verworfen","occ.from_other":"Verworfen bei {name}","occ.from_gone":"Verworfen bei einem Kandidaten oder Gerät, das es nicht mehr gibt","occ.below_min.one":"Zu wenige Läufe bleiben nach diesem Verwerfen: 1, weniger als die {min} für verlässliche Ergebnisse. Läufe wiederherstellen oder auf weitere warten.","occ.below_min.other":"Zu wenige Läufe bleiben nach diesem Verwerfen: {n}, weniger als die {min} für verlässliche Ergebnisse. Läufe wiederherstellen oder auf weitere warten.","occcfm.title":"Die mit Steckdose beschriftete Erfassung vom {when} verwerfen?","occcfm.body":"Dieser Lauf ist eine mit einer Steckdose beschriftete Erfassung und damit gemessene Referenz. Verwerfen schließt ihn für alle Kandidaten und Geräte von Lernen, Neuanpassungen und LLM-Beispielen aus. Er bleibt im Puffer, Validierungswerte ändern sich nicht, und unter „Verworfen“ lässt er sich wiederherstellen.","occcfm.cta":"Lauf verwerfen","occcfm.cancel":"Lauf behalten","toast.confirmed":"„{name}“ als Gerät bestätigt.","toast.renamed":"Umbenannt in „{name}“.","toast.merged":"Kandidaten in „{name}“ zusammengeführt.","toast.dismissed":"„{name}“ verworfen.","banner.reload_required":"PowerGuesser wurde aktualisiert. Die Seite neu laden, um die neue Version zu verwenden.","banner.reload_action":"Seite neu laden","banner.offline":"Verbindung zu Home Assistant unterbrochen. Aktionen sind bis zur Wiederherstellung nicht verfügbar.","banner.conflict":"Dieser Kandidat hat sich geändert oder ist nicht mehr verfügbar, weil ein Lernlauf ihn ersetzt hat. Liste neu laden und erneut versuchen.","banner.conflict_action":"Liste neu laden","error.generic":"Die Aktion ist fehlgeschlagen. Erneut versuchen. ({code})","error.not_loaded":"PowerGuesser läuft nicht. Die Integration neu laden und erneut versuchen.","error.load_heading":"Kandidaten konnten nicht geladen werden","error.load_body":"Prüfen, ob PowerGuesser geladen und die Verbindung zu Home Assistant aktiv ist, dann erneut versuchen.","error.retry":"Erneut versuchen","empty.heading":"Noch keine Kandidaten zur Prüfung","empty.body":"Zuerst einen Lernlauf starten. Kandidaten erscheinen hier, sobald ein Lernlauf wiederkehrende Lasten gefunden hat.","orphans.one":"1 erfasster Lauf hat kein Ziel mehr. Mit den PowerGuesser-Erfassungsaktionen neu zuordnen oder löschen.","orphans.other":"{n} erfasste Läufe haben kein Ziel mehr. Mit den PowerGuesser-Erfassungsaktionen neu zuordnen oder löschen.","forbidden.heading":"Administratorzugriff erforderlich","forbidden.body":"Nur Administratoren können PowerGuesser-Kandidaten prüfen.","chart.unit":"W","chart.gap_legend":"Keine Daten","traces.heading":"Leistungsverläufe","traces.intro":"Rohe Leistung rund um jeden Lauf, beginnend beim Einschaltsprung, um zu beurteilen, ob die Läufe einander ähneln.","traces.load":"Leistungsverläufe laden","traces.hide":"Leistungsverläufe ausblenden","traces.need_evidence":"Verfügbar, sobald die Belege bereit sind.","traces.view_multiples":"Einzelverläufe","traces.view_overlay":"Überlagerung","traces.shown":"{shown} von {total} gespeicherten Läufen angezeigt, neueste zuerst.","traces.all.one":"Der einzige gespeicherte Lauf wird angezeigt.","traces.all.other":"Alle {n} gespeicherten Läufe werden angezeigt.","traces.more.one":"1 weiteren laden","traces.more.other":"{n} weitere laden","traces.loading_more":"Wird geladen…","traces.scale":"Gleicher Maßstab in jedem Feld: 0 bis {x} seit dem Einschalten, 0 bis {y} W.","traces.axis_x":"Zeit seit dem Einschalten","traces.none":"Noch keine Läufe zum Anzeigen. Neue Läufe erscheinen hier, sobald PowerGuesser dieses Muster erneut erkennt.","traces.aged_tile":"Leistungsdaten sind aus dem Puffer gealtert","traces.aged_all":"Für keinen dieser Läufe sind noch Leistungsdaten im 90-Tage-Puffer vorhanden.","traces.gaps":"Datenlücke","traces.error":"Die Leistungsverläufe konnten nicht geladen werden.","traces.tile_label":"Lauf {when}: {duration}, {step}, Spitze {peak}","traces.overlay_label":"{n} Läufe überlagert, Spitze bis {peak}","traces.overlay_dismiss_hint":"Zum Verwerfen eines Laufs „Einzelverläufe“ oder „Letzte Läufe“ verwenden.","traces.dismissed_note.one":"1 verworfener Lauf ist hier ausgeblendet. Siehe „Verworfen“ unter „Letzte Läufe“.","traces.dismissed_note.other":"{n} verworfene Läufe sind hier ausgeblendet. Siehe „Verworfen“ unter „Letzte Läufe“.","traces.all_dismissed":"Alle gespeicherten Läufe sind verworfen.","traces.no_loaded_runs":"Es sind keine geladenen Läufe mehr übrig; die übrigen sind verworfen. Erneut laden, um die aktuellen Läufe zu lesen.","heat.heading":"Wochentag und Uhrzeit","heat.caption.one":"1 erkannter Lauf nach Wochentag und Startstunde ({tz}). Erfasste Läufe, die die Erkennung verpasst hat, werden nicht mitgezählt.","heat.caption.other":"{n} erkannte Läufe nach Wochentag und Startstunde ({tz}). Erfasste Läufe, die die Erkennung verpasst hat, werden nicht mitgezählt.","heat.table_label":"Erkannte Läufe nach Wochentag und Startstunde","heat.corner":"Wochentag und Uhrzeit","heat.cell.one":"{day} {from}–{to}: 1 Lauf","heat.cell.other":"{day} {from}–{to}: {n} Läufe","heat.legend":"Läufe in dieser Stunde","heat.none":"Noch keine erkannten Läufe, daher gibt es nichts darzustellen. Die Heatmap füllt sich, sobald PowerGuesser Läufe erkennt.","heat.unavailable":"Die Heatmap ist erst verfügbar, wenn die Belege neu berechnet wurden.","tab.label":"Bereiche","tab.review":"Prüfung","tab.capture":"Erfassung","tab.devices":"Geräte","tab.share":"Teilen","tab.training":"Training","nav.refresh_tab":"Ansicht aktualisieren","nav.back_devices":"Zurück zu den Geräten","nav.back_compare":"Zurück zu {name}","group.candidates":"Kandidaten","group.devices":"Geräte","kind.switched":"Schaltend","kind.program":"Programm","compare.kind_candidate":"Kandidat","compare.kind_device":"Gerät","action.compare":"Vergleichen mit…","compare.title":"{name} vergleichen mit…","compare.body":"Einen Kandidaten oder ein bestätigtes Gerät auswählen.","compare.cta":"Vergleich anzeigen","compare.cancel":"Vergleich abbrechen","compare.none_selected":"Ein Element zum Vergleichen auswählen.","compare.empty":"Noch nichts zum Vergleichen vorhanden. Auf der Registerkarte Erfassung ein neues Gerät erfassen oder warten, bis PowerGuesser weitere Kandidaten findet.","compare.heading":"Vergleich","compare.change":"Vergleich ändern…","compare.close":"Vergleich schließen","compare.trace_heading":"Median-Leistungsverlauf","compare.legend.one":"{side}: {name}, 1 Lauf","compare.legend.other":"{side}: {name}, Median aus {n} Läufen","compare.band_note":"Band: 10. bis 90. Perzentil der Läufe (flächig für A, schraffiert für B).","compare.no_band":"Zu wenige Läufe für ein Band.","compare.no_trace":"Kein Verlauf verfügbar.","compare.aligned":"Am Einschaltsprung ausgerichtet.","compare.chart_label":"Median-Verläufe von {a} und {b}, am Einschaltsprung ausgerichtet","compare.diff_heading":"Unterschiede","compare.diff_note":"Unterschied ist B minus A.","compare.col_metric":"Messgröße","compare.col_diff":"Unterschied","compare.runs_per_day":"Läufe pro Tag","compare.pattern_heading":"Muster","compare.not_comparable":"nicht vergleichbar","compare.step_note":"Der Sprung eines schaltenden Geräts ist sein Einschaltsprung, der eines Programms sein Plateau; beide sind nicht vergleichbar.","compare.state_none":"Für {name} liegen noch keine Belege vor.","compare.state_pending":"Die Belege für {name} werden noch berechnet.","compare.state_failed":"Die Belege für {name} sind nicht verfügbar.","compare.error":"Der Vergleich konnte nicht geladen werden.","cap.heading":"Erfassung","cap.target.heading":"Erfassungsziel","cap.target.field":"Erfassen für","cap.target.choose":"Ziel auswählen","cap.target.new":"Neues Gerät…","cap.target.hint":"Das Ziel vor Vorschau oder Start auswählen, damit es nicht als sein eigener Zwilling gemeldet wird.","cap.live.heading":"Live-Erfassung","cap.live.idle":"Das Gerät einschalten, „Erfassung starten“ betätigen und nach dem Ausschalten „Erfassung beenden“ betätigen.","cap.start":"Erfassung starten","cap.start_pending":"Wird gestartet…","cap.stop":"Erfassung beenden","cap.stop_pending":"Wird beendet…","cap.cancel":"Erfassung abbrechen","cap.live.recording":"Aufnahme seit {time}. Nach dem Ausschalten des Geräts „Erfassung beenden“ betätigen. Sie endet nach {min} Min. von selbst.","cap.live.target_for":"Erfassung für {name}.","cap.live.settling":"Beendet. Das Abwarten des Ergebnisses dauert 1 bis 3 Minuten.","cap.live.state.recording":"Aufnahme läuft","cap.live.state.resolving":"Wird abgewartet","cap.live.state.done":"Abgeschlossen","cap.live.state.failed":"Fehlgeschlagen","cap.live.state.cancelled":"Abgebrochen","cap.live.state.interrupted":"Unterbrochen","cap.live.failed.no_off_edge":"Es wurde kein Ausschalten gefunden. Möglicherweise lief das Gerät noch, als die Erfassung endete.","cap.live.failed.no_edge_pair":"Es wurde kein Paar aus Ein- und Ausschalten gefunden.","cap.live.failed.timeout":"Die Erfassung ist abgelaufen und wurde automatisch beendet.","cap.live.failed.restart":"Home Assistant wurde während der Erfassung neu gestartet.","cap.live.failed.metered_or_flat":"Der Lauf ist bereits durch ein gemessenes Gerät abgedeckt und hinterlässt keinen Schritt in der unerklärten Leistung.","cap.live.failed.generic":"Die Erfassung wurde nicht abgeschlossen ({code}).","cap.live.busy_elsewhere":"Es ist bereits eine Erfassung offen. Vor einer neuen Erfassung beenden oder abbrechen.","cap.live.none":"Noch keine Erfassung. Eine Live-Erfassung starten, dann erscheint hier das abgeschlossene Ergebnis.","cap.err.invalid_window":"Das Ende muss nach dem Beginn liegen.","cap.err.future_end":"Das Ende liegt in der Zukunft.","cap.err.window_too_long":"Das Fenster ist länger als {max_hours} Stunden.","cap.err.too_short_for_rate":"Das Fenster ist kürzer als {min_seconds} Sekunden und für diesen Zähler zu kurz.","cap.err.interval_too_coarse":"Das Messintervall dieses Zählers ist zu grob, um Sprünge zu erkennen.","cap.err.outside_buffer":"Das Fenster liegt außerhalb der gespeicherten Leistungsdaten.","cap.err.across_gap":"Das Fenster oder die 2 Minuten davor und danach enthalten fehlende Leistungsdaten.","cap.err.ambiguous_local_time":"Diese Ortszeit kommt wegen einer Zeitumstellung zweimal vor. Eine Zeit außerhalb der doppelten Stunde wählen.","cap.err.nonexistent_local_time":"Diese Ortszeit gibt es wegen einer Zeitumstellung nicht.","cap.err.name":"Einen Gerätenamen für das neue Gerät eingeben.","cap.err.target":"Das Ziel existiert nicht mehr. Ein anderes auswählen.","cap.err.store_full":"Der Erfassungsspeicher ist voll mit Lernerfassungen. Zuerst eine löschen.","chart.empty":"Keine Leistungsdaten in diesem Zeitraum. Einen anderen Zeitraum wählen oder mit „Früher“ und „Später“ blättern.","chart.residual_name":"Unerklärte Leistung","chart.residual_summary":"Unerklärte Leistung, {from} bis {to}: {min} bis {max} W.","chart.residual_gaps.one":"1 Datenlücke.","chart.residual_gaps.other":"{n} Datenlücken.","chart.error":"Die Leistungsdaten konnten nicht geladen werden.","chart.loaded_at":"Geladen um {time}","chart.stale_buffer":"Der neueste Messwert stammt von {when}. PowerGuesser erhält derzeit möglicherweise keine Leistungsdaten.","win.heading":"Vergangenes Fenster auswählen","win.intro":"Den Zeitraum markieren, in dem das Gerät lief. PowerGuesser rastet auf die echten Ein- und Ausschaltsprünge ein.","win.range_label":"Zeitraum","win.earlier":"Früher","win.later":"Später","win.buffer_start":"Die gespeicherten Leistungsdaten beginnen {when}.","win.loading_range":"{range} wird geladen…","win.arm":"Fenster auswählen","win.disarm":"Auswahl beenden","win.armed_hint":"Über das Diagramm ziehen, um das Fenster zu markieren.","win.zoom_hint":"Einen Punkt im Diagramm auswählen, um auf 6 Stunden zu zoomen, dann das Fenster markieren.","win.start":"Fensterbeginn","win.end":"Fensterende","win.tz":"Zeiten in {tz}.","win.span":"Ausgewählt: {duration}","win.status_none":"Kein Fenster ausgewählt.","win.status_set":"Fenster ausgewählt: {from} bis {to}, {duration}. Griffe oder Zeiten anpassen, dann die Vorschau ansehen.","win.too_short_drag":"Die Auswahl war zu kurz. Einen längeren Bereich ziehen.","win.handle_start":"Griff für den Fensterbeginn","win.handle_end":"Griff für das Fensterende","win.clear":"Auswahl löschen","win.preview":"Eingerastetes Fenster ansehen","win.preview_pending":"Vorschau wird erstellt…","win.stale":"Das Fenster hat sich seit der Vorschau geändert. Vor dem Erstellen die Vorschau erneut ansehen.","win.legend_draft":"Ausgewähltes Fenster","result.heading_preview":"Vorschau des eingerasteten Fensters","result.heading_settled":"Letzte Erfassung","result.nothing_saved":"Es wird nichts gespeichert, bevor die Erfassung erstellt wird.","result.stale_chip":"Veraltet","result.resnap_chip":"Einrastung geändert","result.resnap":"Das eingerastete Fenster hat sich während der Prüfung geändert. Das neue Ergebnis prüfen, dann erneut erstellen.","result.verdict.clean":"Sauber","result.verdict.contaminated":"Verunreinigt","result.verdict.ambiguous":"Mehrdeutig","result.verdict.none":"Kein Paar gefunden","result.verdict_text.clean":"Ein klares Paar aus Ein- und Ausschalten. Es kann PowerGuesser etwas beibringen.","result.verdict_text.contaminated":"Es wird wegen der folgenden Punkte nicht zum Lernen verwendet.","result.verdict_text.ambiguous":"Zwei Paare passen etwa gleich gut, daher wird es nicht zum Lernen verwendet. Ein engeres Fenster um den gemeinten Lauf zeichnen.","result.flag.inside_edges":"Innerhalb des Laufs gibt es weitere Sprünge.","result.flag.magnitude_mismatch":"Ein- und Ausschaltsprung unterscheiden sich in der Größe.","result.flag.timing_pm_1_sample":"Der Zeitpunkt ist um etwa einen Messwert unsicher.","result.on":"Eingeschaltet","result.off":"Ausgeschaltet","result.window_echo":"Gewähltes Fenster: {from} bis {to}","result.similar_heading":"Am ähnlichsten","result.similar_none":"Nichts Ähnliches gefunden.","result.twin":"Fast identisch","result.twin_text":"Das sieht genauso aus wie {name}. Es kann trotzdem erstellt werden.","result.earlier.one":"1 früherer Lauf in den letzten {days} Tagen sieht so aus.","result.earlier.other":"{n} frühere Läufe in den letzten {days} Tagen sehen so aus.","result.earlier_unavailable":"Frühere Läufe konnten nicht gezählt werden.","result.teaching_yes":"Wird zum Lernen verwendet.","result.teaching_no":"Wird nicht zum Lernen verwendet.","result.target_gone":"Das Ziel dieser Erfassung existiert nicht mehr. Neu zuordnen oder löschen.","result.create":"Erfassung erstellen","result.create_pending":"Wird erstellt…","result.create_none_hint":"Nichts zu speichern: Es wurde kein Paar gefunden.","result.created":"Gespeichert. Es erscheint jetzt unter Prüfung als „{name}“.","result.open_review":"Prüfung öffnen","result.delete":"Erfassung löschen","result.reassign":"Erfassung neu zuordnen…","capdel.title":"Diese Erfassung löschen?","capdel.body":"Sie wird aus PowerGuesser entfernt und lernt nichts mehr. Die Leistungsdaten bleiben unverändert.","capdel.cta":"Erfassung löschen","capdel.cancel":"Erfassung behalten","capdel.pending":"Wird gelöscht…","capre.title":"Erfassung neu zuordnen","capre.body":"Das Ziel auswählen, dem diese Erfassung beigebracht werden soll.","capre.cta":"Erfassung neu zuordnen","capre.cancel":"Zuordnung behalten","capre.pending":"Wird neu zugeordnet…","toast.capture_created":"Erfassung für „{name}“ gespeichert.","toast.capture_deleted":"Erfassung gelöscht.","toast.capture_reassigned":"Erfassung „{name}“ neu zugeordnet.","dev.heading_count":"Geräte ({n})","dev.note":"Bestätigte Geräte mit Validierungs- und Drift-Status. Ausstehende Aktualisierungen lassen sich hier annehmen oder verwerfen, und Kandidaten lassen sich in ein Gerät zusammenführen.","dev.empty.heading":"Noch keine bestätigten Geräte","dev.empty.body":"Einen Kandidaten unter Prüfung bestätigen, dann erscheint er hier.","dev.error_heading":"Geräte konnten nicht geladen werden","dev.detail_empty":"Ein Gerät auswählen, um Details zu sehen.","dev.chip.unvalidated":"Nicht validiert","dev.chip.validated_session":"Validiert (Steckdosen-Sitzung)","dev.chip.validated_class":"Validiert (Vergleichssteckdosen)","dev.chip.drift":"Drift erkannt","dev.row.error":"Energiefehler {pct} %","dev.row.no_figure":"Noch keine Validierungswerte","dev.figure.validated":"Energiefehler {pct} % gegenüber echten Steckdosenmessungen","dev.figure.unvalidated":"Nicht validiert: Es hat noch keine Validierung bestanden. Die Schätzungen sind vorläufig.","dev.val.heading":"Validierung","dev.val.error":"Energiefehler","dev.val.basis.plug_session":"Gemessen in einer Steckdosen-Sitzung von {from} bis {to}.","dev.val.basis.class_holdout":"Median von {peers} vergleichbaren Steckdosengeräten (Klasse {class}) im letzten 7-Tage-Prüfzeitraum.","dev.val.nde":"Normierter Fehler (NDE)","dev.val.mae":"Mittlerer absoluter Fehler","dev.val.baseline":"Basis-NDE (Konstantleistungs-Schätzung)","dev.val.events":"Gemessene Steckdosen-Ereignisse","dev.val.holdout":"Prüfzeitraum (Holdout)","dev.val.cutoff":"Trainiert bis","dev.val.unvalidated_heading":"Nicht validiert","dev.val.unvalidated_body":"Noch keine Steckdosenmessung hat dieses Gerät bestätigt, daher sind seine Schätzungen vorläufig.","dev.val.split":"Konsistenzprüfung auf den Lerndaten: {pct} % Energieabweichung. Das ist keine gemessene Genauigkeit.","val.excluded.one":"1 Lauf vom Lernen ausgeschlossen. Die Validierungswerte bleiben davon unberührt.","val.excluded.other":"{n} Läufe vom Lernen ausgeschlossen. Die Validierungswerte bleiben davon unberührt.","drift.heading":"Drift","drift.none":"Kein Drift erkannt.","drift.insufficient":"Nicht genug Belege, um Drift zu beurteilen.","drift.since":"Seit {date}","drift.reason.match_score_low":"Erkennungen passen schlechter zum gelernten Muster als zuvor.","drift.reason.edges_refused":"Mehr Sprünge als zuvor werden abgelehnt.","drift.reason.validation_error_rising":"Der Fehler gegenüber echten Steckdosenmessungen steigt.","drift.reason.unknown":"Grund: {code}","report.heading":"Letzter Validierungsbericht","report.run_at":"Bericht vom {when}","report.state.none":"Kein Bericht","report.state.refused":"Abgelehnt","report.state.not_passed":"Gemessen, nicht bestanden","report.state.passed":"Bestanden","report.none":"Noch kein Validierungsbericht. Einen im Tab „Training“ starten oder die Aktion run_validation in Home Assistant ausführen.","report.refused":"Der letzte Validierungslauf wurde abgelehnt: {reason}","report.reason.no_shadow_set":"es gibt noch keinen gelernten Datensatz zum Validieren. Zuerst einen Lernlauf starten.","report.reason.grid_mismatch":"das Messintervall des Zählers hat sich seit dem Lernen geändert.","report.reason.event_types_mismatch":"die aktivierten Ereignistypen haben sich seit dem Lernen geändert.","report.reason.insufficient_data":"es sind zu wenig Daten vorhanden: mindestens {min_usable_days} nutzbare Tage und {min_covered_holdout_days} abgedeckte Prüftage nötig.","report.reason.unknown":"Grundcode {code}.","report.not_passed":"Gemessene Steckdosengeräte: {n}. Keines hat die Schwellen bestanden, daher bleiben alle Schätzungen nicht validiert.","report.passed":"Gemessene Steckdosengeräte: {n}, bestanden: {p}.","report.classes_passed":"Bestandene Klassen: {p} von {n}","report.sessions_passed":"Bestandene Sitzungen: {p} von {n}","report.show":"Berichtsdetails anzeigen","report.hide":"Berichtsdetails ausblenden","report.classes":"Klassen","report.classes_none":"Für keine Klasse liegt ein Wert vor.","report.col.class":"Klasse","report.col.peers":"Vergleichsgeräte","report.col.passing":"Bestanden","report.col.median":"Medianfehler","report.col.max":"Größter Fehler","report.col.result":"Ergebnis","report.col.device":"Gerät","report.col.window":"Zeitraum","report.col.error":"Energiefehler","report.result.pass":"Bestanden","report.result.fail":"Nicht bestanden","report.session_reason.insufficient_data":"Zu wenig Daten","report.session_reason.model_error":"Modellfehler","report.session_reason.unknown":"Grundcode {code}.","report.sessions":"Steckdosen-Sitzungen","report.sessions_none":"Keine Steckdosen-Sitzungen.","report.thresholds":"Schwellen","report.th.max_device_error_pct":"Größter Energiefehler eines Geräts","report.th.min_events_pass":"Steckdosen-Ereignisse zum Bestehen","report.th.min_events_figure":"Steckdosen-Ereignisse für einen Wert","report.th.min_usable_days":"Nötige nutzbare Tage","report.th.min_covered_holdout_days":"Nötige abgedeckte Prüftage","report.th.class_min_passing":"Nötige bestandene Vergleichsgeräte je Klasse","report.th.class_max_median_pct":"Größter Medianfehler einer Klasse","report.th.class_max_peer_pct":"Größter Einzelfehler eines Vergleichsgeräts","report.holdout":"Prüfzeitraum (Holdout)","report.cutoff":"Trainiert bis","prop.heading":"Aktualisierung verfügbar","prop.source.learning":"Aus einem Lernlauf","prop.source.capture":"Aus Erfassungen","prop.source.merge":"Aus einer Zusammenführung","prop.source.unknown":"Aus einer anderen Quelle ({code})","prop.intro":"PowerGuesser schlägt neue Erkennungsparameter für dieses Gerät vor. Bis zur Annahme ändert sich nichts. Das Gerät behält seine Sensoren, Entitäts-IDs und den Energiezähler.","prop.score":"Score der Validierungstage","prop.active":"Aktive Version","prop.proposed":"Vorgeschlagene Version","prop.change":"Änderung","prop.score_note":"Beide Versionen wurden auf den Validierungstagen desselben Lernlaufs nachgespielt. Das ist eine Prüfung auf Verschlechterung, keine gemessene Genauigkeit.","prop.score_basis_unknown":"Score-Grundlage: {code}. Das ist eine Konsistenzprüfung, keine gemessene Genauigkeit.","prop.ev.heading":"Worauf diese Aktualisierung beruht","prop.ev.proposed_at":"Vorgeschlagen","prop.ev.captures":"Verwendete erfasste Läufe","prop.ev.merged":"Zusammengeführt aus","prop.ev.added":"Hinzugefügte Läufe","prop.validation_note":"Die Validierung gegen echte Steckdosenmessungen gehört zur aktiven Version und wird durch diesen Vorschlag nicht verändert.","prop.reversible":"Die bisherige Version bleibt erhalten. Wiederherstellen mit „Zurückrollen…“ bei den Parameterversionen des Geräts.","prop.discard_hint":"Beim Verwerfen bleibt die aktive Version bestehen. Ein späterer Lernlauf oder eine Erfassung kann erneut etwas vorschlagen.","prop.accept":"Aktualisierung annehmen","prop.accept_pending":"Wird angenommen…","prop.discard":"Aktualisierung verwerfen","prop.discard_pending":"Wird verworfen…","chip.update_available":"Aktualisierung verfügbar","toast.prop_accepted":"Aktualisierung für „{name}“ angenommen.","toast.prop_discarded":"Aktualisierung für „{name}“ verworfen.","banner.prop_stale":"Diese Aktualisierung hat sich geändert oder ist nicht mehr verfügbar, weil eine neuere sie ersetzt hat. Gerät neu laden und erneut versuchen.","banner.prop_stale_action":"Gerät neu laden","toast.occ_dismissed":"Lauf vom {when} verworfen.","toast.occ_dismissed_low":"Lauf vom {when} verworfen. Die Läufe liegen jetzt unter dem empfohlenen Minimum, siehe Hinweis unter „Letzte Läufe“.","toast.occ_restored":"Lauf wiederhergestellt.","banner.occ_stale":"Dieser Lauf ist nicht mehr aufgeführt, weil die Belege neu berechnet wurden. Neu laden, um die aktuellen Läufe zu sehen.","banner.occ_stale_action":"Läufe neu laden","action.merge_device":"In Gerät zusammenführen…","chip.merge_pending":"Zusammenführung ausstehend","chip.merge_returned":"Zusammenführung nicht übernommen","mrg.dev.open":"Kandidat hinzufügen…","mrg.dev.title":"Kandidaten zu „{name}“ hinzufügen","mrg.dev.body":"PowerGuesser passt dieses Gerät mit den Läufen der ausgewählten Kandidaten neu an und prüft das Ergebnis auf zurückgehaltenen Tagen. Jetzt ändert sich nichts: Besteht die Neuanpassung die Prüfung, erscheint sie auf dieser Seite als Aktualisierung, die sich annehmen oder verwerfen lässt. Die ausgewählten Kandidaten sind in der Prüfung ausgeblendet, solange die Zusammenführung aussteht.","mrg.dev.field":"Kandidaten, die diesem Gerät hinzugefügt werden","mrg.dev.none":"Zurzeit lässt sich kein Kandidat hinzufügen. Nur geschaltete Kandidaten, die in der Prüfung sichtbar sind und nicht bereits auf eine Zusammenführung warten, lassen sich hinzufügen.","mrg.dev.replace_note":"Für dieses Gerät steht bereits eine Zusammenführung aus. Eine weitere passt das Gerät mit allen ausstehenden Kandidaten neu an und ersetzt den offenen Vorschlag.","mrg.dev.cta":"Zusammenführung starten","mrg.dev.cancel":"Zusammenführen abbrechen","mrg.dev.pending":"Zusammenführung wird gestartet…","mrg.cand.title":"„{name}“ in ein Gerät zusammenführen","mrg.cand.body":"PowerGuesser passt das gewählte Gerät mit den Läufen dieses Kandidaten neu an und prüft das Ergebnis auf zurückgehaltenen Tagen. Jetzt ändert sich nichts: Besteht die Neuanpassung die Prüfung, erscheint sie am Gerät als Aktualisierung, die sich annehmen oder verwerfen lässt. Dieser Kandidat ist in der Prüfung ausgeblendet, solange die Zusammenführung aussteht. Um Kandidaten miteinander zu kombinieren, stattdessen „Kandidaten zusammenführen…“ verwenden.","mrg.cand.field":"Gerät","mrg.cand.none":"Es ist kein bestätigtes geschaltetes Gerät verfügbar. Zuerst einen Kandidaten als Gerät bestätigen.","mrg.cand.none_selected":"Ein Gerät auswählen.","mrg.cand.cta":"Zusammenführung starten","mrg.cand.cancel":"Zusammenführen abbrechen","mrg.cand.pending":"Zusammenführung wird gestartet…","mrg.open_device":"Gerät öffnen","toast.mrg_started":"Zusammenführung gestartet. „{name}“ ist in der Prüfung ausgeblendet, bis das Ergebnis vorliegt.","toast.mrg_started_device":"Zusammenführung von „{name}“ in „{device}“ gestartet. Den Vorschlag auf der Geräteseite prüfen.","banner.mrg_start_stale":"Ein Kandidat oder dieses Gerät hat sich geändert, während die Auswahl geöffnet war. Neu laden und erneut versuchen.","mrg.review_note.one":"1 Kandidat ist ausgeblendet, solange seine Zusammenführung in ein Gerät aussteht. Er erscheint hier wieder, wenn sie nicht übernommen wird.","mrg.review_note.other":"{n} Kandidaten sind ausgeblendet, solange ihre Zusammenführung in ein Gerät aussteht. Sie erscheinen hier wieder, wenn sie nicht übernommen wird.","mrg.pend.heading":"Zusammenführung läuft","mrg.pend.body":"PowerGuesser passt dieses Gerät mit den Läufen der unten genannten Kandidaten neu an. Das kann einige Minuten dauern. Am Gerät hat sich nichts geändert. Besteht das Ergebnis die Prüfungen, erscheint es hier als Aktualisierung zum Annehmen.","mrg.pend.list_label":"Kandidaten dieser Zusammenführung","mrg.pend.outcome_hint":"Besteht eine Prüfung nicht, kehren die Kandidaten mit der Begründung in die Prüfung zurück.","prop.intro_merge":"Es wurde angefordert, Kandidaten in dieses Gerät zusammenzuführen. PowerGuesser hat es mit deren Läufen neu angepasst und schlägt das Ergebnis vor. Bis zur Annahme ändert sich nichts. Die Kandidaten bleiben bis dahin in der Prüfung ausgeblendet. Das Gerät behält seine Sensoren, Entitäts-IDs und den Energiezähler.","prop.score_note.merge_holdout":"Beide Versionen wurden auf denselben {days} zurückgehaltenen Tagen nachgespielt, die die Neuanpassung nie gesehen hat. Das ist eine Prüfung auf Verschlechterung, keine gemessene Genauigkeit.","prop.mrg.heading":"Was diese Zusammenführung ändert","prop.mrg.runs.one":"1 Lauf","prop.mrg.runs.other":"{n} Läufe","prop.mrg.range":"{first} bis {last}","prop.mrg.dup":"Bereits gezählt","prop.mrg.kept":"Aktuelle Läufe weiterhin zugeordnet","prop.mrg.kept_value":"{x} von {y}","prop.mrg.cutoff":"Angepasst auf Daten vor","prop.mrg.cutoff_note":"Die letzten {days} Tage wurden zurückgehalten und nie für die Anpassung verwendet.","prop.mrg.checks":"Diese Aktualisierung wurde nur vorgeschlagen, weil sie die Qualitätsprüfung, den Vergleich mit der aktuellen Version auf denselben Tagen und die Prüfung bestanden hat, dass die aktuellen Läufe des Geräts weiterhin zugeordnet werden.","prop.mrg.plug_notice":"Die Steckdosen-Verknüpfung kann durch diese Zusammenführung entfallen oder sich ändern. Mit dem Annehmen endet die laufende Steckdosen-Validierungssitzung, wie bei jeder neuen Version. Danach die Verknüpfung prüfen.","prop.mrg.multimodal_notice":"Die hinzugefügten Läufe sehen nach zwei verschiedenen Betriebsarten aus. Das Zusammenführen kann das Modell dieses Geräts verwischen. Vor dem Annehmen die Score-Änderung prüfen.","prop.mrg.undo_hint":"Nach dem Annehmen lässt sich diese Zusammenführung auf dieser Seite rückgängig machen, solange keine neuere Version aktiv ist. Die Kandidaten kehren dann in die Prüfung zurück.","prop.mrg.discard_hint":"Beim Verwerfen kehren die Kandidaten mit der Begründung in die Prüfung zurück. Das Gerät bleibt unverändert.","toast.mrg_accepted":"Zusammenführung für „{name}“ angenommen.","toast.mrg_discarded":"Zusammenführung für „{name}“ verworfen. Die Kandidaten sind wieder in der Prüfung.","mrg.undo.heading":"Letzte Zusammenführung","mrg.undo.body":"Zusammengeführt am {when}:","mrg.undo.body_nonames":"Zusammengeführt am {when}.","mrg.undo.list_label":"Zusammengeführte Kandidaten","mrg.undo.hint":"Das Rückgängigmachen stellt die Version vor der Zusammenführung wieder her, entfernt die zusammengeführten Namen von diesem Gerät und bringt die Kandidaten in die Prüfung zurück. Sensoren, Entitäts-IDs und der Energiezähler bleiben erhalten.","mrg.undo.open":"Zusammenführung rückgängig machen…","mrg.undo.blocked":"Es gibt neuere Versionen; diese zuerst zurücksetzen, dann die Zusammenführung rückgängig machen.","mrg.undo.title":"Die Zusammenführung in „{name}“ rückgängig machen?","mrg.undo.dialog_body":"Dadurch wird die Parameterversion vor der Zusammenführung wiederhergestellt und die zusammengeführten Namen werden von diesem Gerät entfernt. Die Kandidaten kehren in die Prüfung zurück. Nichts wird gelöscht: Versionen, Sensoren, Entitäts-IDs, der Energiezähler und die Läufe der Kandidaten bleiben erhalten. Eine spätere Zusammenführung braucht eine neue Neuanpassung und einen neuen Vorschlag.","mrg.undo.cta":"Zusammenführung rückgängig machen","mrg.undo.cancel":"Zusammenführung behalten","mrg.undo.pending":"Wird rückgängig gemacht…","toast.mrg_undone":"Zusammenführung für „{name}“ rückgängig gemacht. Die Kandidaten sind wieder in der Prüfung.","banner.mrg_undo_stale":"Diese Zusammenführung lässt sich nicht mehr rückgängig machen, weil sich das Gerät geändert hat. Gerät neu laden, um den aktuellen Stand zu sehen.","banner.mrg_undo_blocked":"Es gibt neuere Versionen; diese zuerst zurücksetzen, dann die Zusammenführung rückgängig machen.","dev.versions.heading":"Parameterversionen","dev.versions.lead":"Jede übernommene Aktualisierung und jede Zusammenführung wird als Version gespeichert. Beim Zurückrollen wird eine frühere Version wiederhergestellt; das Gerät behält Sensoren, Entitäts-IDs und Energiesumme.","dev.versions.col.version":"Version","dev.versions.col.source":"Quelle","dev.versions.col.accepted":"Übernommen","dev.versions.col.state":"Status","dev.versions.source.confirm":"Bestätigt","dev.versions.source.proposal":"Aktualisierung","dev.versions.source.capture":"Aufnahme","dev.versions.source.merge":"Zusammenführung","dev.versions.source.learning":"Lernlauf","dev.versions.source.other":"Sonstige","dev.versions.state.active":"Aktiv","dev.versions.state.merge_undone":"Zusammenführung rückgängig","dev.versions.row":"Version {v}","dev.versions.rollback":"Zurückrollen…","dev.versions.rollback_aria":"Auf Version {v} zurückrollen","dev.versions.rollback_aria_active":"Version {v} ist die aktive Version","dev.versions.rollback_aria_merge_undone":"Version {v} ist eine rückgängig gemachte Zusammenführung und kann nicht wiederhergestellt werden","dev.versions.only_one":"Es gibt nur eine Version, daher gibt es nichts zum Zurückrollen.","dev.versions.stale":"Die Versionen wurden anderswo geändert, daher wurde nichts zurückgerollt. Das Gerät neu laden, dann erneut versuchen.","dev.rollback.title":"Auf Version {v} zurückrollen?","dev.rollback.body":"Das Gerät behält Sensoren, Entitäts-IDs und Energiesumme. Nur die Erkennungsparameter wechseln auf die von Version {v}.","dev.rollback.merge_note":"Dabei wird auch eine übernommene Zusammenführung rückgängig gemacht, und ihre Kandidaten kehren zur Prüfung zurück.","dev.rollback.keep":"Aktuelle Version behalten","dev.rollback.cta":"Zurückrollen","dev.rollback.pending":"Wird zurückgerollt…","dev.toast.rolled_back":"Auf Version {v} zurückgerollt.","dev.rename.open":"Umbenennen…","dev.rename.title":"Gerät umbenennen","dev.rename.stale":"Dieses Gerät wurde anderswo geändert, daher wurde es nicht umbenannt. Das Gerät neu laden, dann erneut versuchen.","dev.toast.renamed":"Gerät umbenannt.","mrg.out.title":"Zusammenführung in „{device}“ nicht übernommen","mrg.out.title_noname":"Zusammenführung nicht übernommen","mrg.out.scores":"Aktiv {current}, Neuanpassung {new}","mrg.out.reason.gate_failed":"Die Neuanpassung hat die Qualitätsprüfung nicht bestanden. Das Gerät wurde nicht verändert.","mrg.out.reason.ab_failed":"Auf denselben zurückgehaltenen Tagen war die Neuanpassung schlechter als die aktuelle Version. Das Gerät wurde nicht verändert.","mrg.out.reason.retention_failed":"Die Neuanpassung hätte zu viele der aktuellen Läufe des Geräts nicht mehr zugeordnet. Das Gerät wurde nicht verändert.","mrg.out.reason.refit_error":"Die Neuanpassung ist mit einem Fehler fehlgeschlagen. Das Gerät wurde nicht verändert. Später erneut versuchen; Details stehen im Home-Assistant-Protokoll.","mrg.out.reason.discarded":"Die vorgeschlagene Zusammenführung wurde verworfen. Das Gerät wurde nicht verändert.","mrg.out.reason.target_gone":"Das Zielgerät wurde stillgelegt, gelöscht oder ist nicht mehr bestätigt.","mrg.out.reason.run_dismissed":"Ein für diese Zusammenführung verwendeter Lauf wurde verworfen, daher wurde der Vorschlag zurückgezogen. Erneut zusammenführen, um ohne ihn neu anzupassen.","mrg.out.reason.undone":"Die Zusammenführung in dieses Gerät wurde rückgängig gemacht. Dieser Kandidat ist wieder in der Prüfung.","mrg.out.reason.insufficient_data":"Für die Prüfung der Neuanpassung lagen vor und während der zurückgehaltenen Tage nicht genug Daten vor. Das Gerät wurde nicht verändert. Erneut versuchen, wenn mehr Tage aufgezeichnet sind.","mrg.out.reason.unknown":"Zusammenführung nicht übernommen ({code}). Das Gerät wurde nicht verändert.","bkf.open":"Verlauf nachtragen…","bkf.card.heading":"Nachgetragener Verlauf","bkf.card.heading_job":"Verlauf nachtragen","bkf.card.range":"Zeitraum","bkf.card.written":"Geschrieben","bkf.card.total":"Hinzugefügte Energie","bkf.kwh":"{kwh} kWh","bkf.chip.stale":"Veraltet","bkf.chip.unverified":"Nicht bestätigt","bkf.card.stale_note":"Die Parameter des Geräts haben sich nach diesem Nachtragen geändert. Erneut ausführen, um den Zeitraum durch das zu ersetzen, was die aktuelle Version gezählt hätte.","bkf.card.unverified_note":"Das Schreiben dieses nachgetragenen Verlaufs wurde unterbrochen. Entfernen, dann erneut ausführen.","bkf.card.entity_missing":"Der Energiesensor des Geräts fehlt, daher lässt sich dieser nachgetragene Verlauf derzeit nicht ändern. Er bleibt aufgezeichnet, bis der Sensor wieder da ist.","bkf.card.rerun":"Erneut ausführen…","bkf.card.remove":"Nachgetragenen Verlauf entfernen…","bkf.card.ready":"Eine Vorschau ist bereit: {kwh} kWh über {days} Tage.","bkf.card.review":"Vorschau prüfen…","bkf.card.failed":"Die Vorschau ist fehlgeschlagen. Erneut versuchen; bei wiederholtem Fehlschlag das Home-Assistant-Protokoll prüfen.","bkf.card.cancelled":"Die Vorschau wurde abgebrochen.","bkf.card.retry":"Erneut versuchen","bkf.progress.label":"Erkennung wird über den Puffer erneut abgespielt","bkf.progress.day":"Tag {i} von {n}","bkf.progress.starting":"Starten…","bkf.job.cancel":"Nachtragen abbrechen","bkf.job.cancelling":"Wird abgebrochen…","bkf.dlg.title":"Verlauf nachtragen für „{name}“","bkf.dlg.running_body":"PowerGuesser spielt die Live-Erkennung Tag für Tag über den gepufferten Verlauf erneut ab. Dieser Dialog kann geschlossen werden; die Vorschau läuft weiter und erscheint am Gerät.","bkf.dlg.total":"Hinzuzufügende Energie","bkf.dlg.days":"Abgedeckte Tage","bkf.dlg.skipped":"Übersprungene Stunden (Lücken)","bkf.dlg.range":"Zeitraum","bkf.dlg.coverage":"Eine Stunde erhält nur dann einen Wert, wenn mindestens {pct} % ihrer Messwerte vorhanden sind; andere Stunden erhalten keinen Wert, nie null.","bkf.dlg.validation":"Validierung","bkf.dlg.estimate":"Dieses Gerät ist nicht durch eine Steckdosenmessung validiert. Die nachgetragene Energie ist eine Schätzung.","bkf.dlg.ack":"Mir ist bekannt, dass die nachgetragene Energie eine Schätzung ist.","bkf.dlg.plug":"Eine Steckdose misst diese Last bereits ({plugs}). Ihre Leistung wird vor der Erkennung abgezogen, daher kann das Nachtragen weniger zählen als das Gerät verbraucht hat.","bkf.dlg.plug_parent":"Die Steckdose hängt im Energie-Dashboard unter einem übergeordneten Zähler. Prüfen, dass der übergeordnete Zähler diese Energie nicht ein zweites Mal zählt.","bkf.dlg.dismissals":"Verworfene Läufe ändern dies nicht; es spiegelt wider, was die Live-Erkennung gezählt hätte.","bkf.dlg.replace":"Ein erneutes Nachtragen ersetzt diesen Zeitraum. Der Live-Sensor und sein Energiezähler ändern sich nicht.","bkf.dlg.replace_existing":"Das Schreiben ersetzt den am {when} nachgetragenen Verlauf.","bkf.dlg.days_show":"Werte pro Tag anzeigen ({n})","bkf.dlg.days_hide":"Werte pro Tag ausblenden","bkf.dlg.col_date":"Tag","bkf.dlg.col_kwh":"Energie (kWh)","bkf.dlg.col_coverage":"Abdeckung","bkf.dlg.col_gaps":"Lücken","bkf.dlg.no_data":"Keine Daten","bkf.dlg.gap_hours":"{n} h übersprungen","bkf.dlg.no_gaps":"Keine","bkf.dlg.empty":"Keine Stunde im Puffer hat genug Messwerte, es gibt also nichts zu schreiben.","bkf.dlg.close":"Schließen","bkf.dlg.write":"Nachgetragenen Verlauf schreiben","bkf.dlg.writing":"Wird geschrieben…","bkf.rm.title":"Den nachgetragenen Verlauf von „{name}“ entfernen?","bkf.rm.body":"Dies entfernt {kwh} kWh nachgetragenen Verlauf von {from} bis {to}. Live-Verlauf, Sensor und Energiezähler bleiben unverändert.","bkf.rm.cancel":"Verlauf behalten","bkf.rm.cta":"Verlauf entfernen","bkf.rm.pending":"Wird entfernt…","toast.bkf_written":"Nachgetragener Verlauf für „{name}“ geschrieben.","toast.bkf_removed":"Nachgetragener Verlauf für „{name}“ entfernt.","toast.bkf_cancelled":"Vorschau abgebrochen.","banner.bkf_stale":"Die Vorschau passt nicht mehr zum Gerät. Das Nachtragen erneut ausführen.","banner.bkf_remove_stale":"Dieser nachgetragene Verlauf hat sich geändert. Gerät neu laden, um den aktuellen Stand zu sehen.","banner.bkf_reload":"Gerät neu laden","bkf.refused.busy":"Ein anderer PowerGuesser-Job läuft. Erneut versuchen, wenn er fertig ist.","bkf.refused.not_confirmed":"Nur ein bestätigtes Gerät kann nachgetragen werden.","bkf.refused.model_unavailable":"Die Live-Erkennung nutzt das Modell dieses Geräts derzeit nicht (zum Beispiel nach einer Änderung des Abtastintervalls), es gibt also nichts erneut abzuspielen.","bkf.refused.entity_missing":"Der Energiesensor des Geräts fehlt.","bkf.refused.not_recorded":"Der Recorder zeichnet den Energiesensor dieses Geräts nicht auf, sein Verlauf kann also nicht geschrieben werden.","bkf.refused.no_live_history":"Für dieses Gerät ist noch keine Live-Stunde an Energiestatistik aufgezeichnet. Warten, bis die erste Live-Stunde aufgezeichnet ist, dann erneut versuchen.","bkf.refused.already_covered":"Der Live-Verlauf reicht bereits bis zum Beginn der gepufferten Daten zurück, es gibt also nichts nachzutragen.","bkf.refused.acknowledge_required":"Bestätigen, dass die nachgetragene Energie eine Schätzung ist.","bkf.refused.preview_required":"Zuerst die Vorschau ausführen; nur ein Vorschauergebnis wird geschrieben.","bkf.refused.nothing_to_write":"Es gibt nichts zu schreiben: keine Stunde hat genug Messwerte.","bkf.refused.unit_unsupported":"Der Energiesensor verwendet eine Einheit, die PowerGuesser nicht umrechnen kann.","bkf.refused.verify_failed":"Der Recorder hat die Änderung nicht bestätigt. Es wurde nichts weiter geschrieben; das Home-Assistant-Protokoll prüfen.","bkf.refused.worker_failed":"Das erneute Abspielen ist fehlgeschlagen. Erneut versuchen; bei wiederholtem Fehlschlag das Home-Assistant-Protokoll prüfen.","bkf.refused.invalid_request":"Die Anfrage war nicht gültig.","share.heading":"Profil teilen","share.intro":"Diese Seite zeigt genau, was eine teilbare Profildatei enthält. Sie lässt sich auf diesem Gerät speichern oder, falls gewünscht, zum PowerGuesser-Projekt hochladen. Es wird nichts gesendet, solange das Hochladen weiter unten nicht aktiviert wird.","share.included.heading":"Was die Datei enthält","share.included.sig":"Signaturen und Fingerabdrücke von Geräten und Kandidaten, jeweils mit einer Kategorie","share.included.traces":"Leistungsverläufe und Aufnahmen, mit Zeiten relativ zum Beginn jedes Laufs","share.included.validation":"Validierungsergebnisse","share.included.hour":"Die lokale Tagesstunde (0 bis 23), zu der jeder Lauf begann","share.included.phase":"Für jedes Gerät und jeden Kandidaten die Phase (L1, L2 oder L3), auf der seine Last überwiegend liegt, und wie sich jeder seiner Leistungszustände auf die drei Phasen verteilt, sofern Leistung pro Phase eingerichtet ist","share.included.window":"Nur wenn unten aktiviert: ein Fenster mit Gesamtleistung und unerklärter Leistung","share.excluded":"Nie in der Datei: Namen, Entitäts-IDs, Standort, Zeitzone, Datumsangaben sowie die Solar-, Netz- und Batterieverläufe.","share.consent.heading":"Leistungsfenster","share.consent.label":"Ein Fenster mit Gesamtleistung und unerklärter Leistung einschließen, als Mittelwerte von mindestens 5 Minuten","share.consent.body":"Standardmäßig aus. Wenn aktiviert, enthält die Datei zusätzlich einen Abschnitt der Gesamtleistung des Hauses und des Anteils, den PowerGuesser nicht erklären kann, als Mittelwerte von mindestens 5 Minuten mit Zeiten relativ zum Beginn des Abschnitts. Tagesmuster, etwa wann das Haus leer ist oder wann die Sonne aufgeht, sind in den Werten weiterhin erkennbar. Diese Einstellung wird sofort gespeichert und macht die Vorschau veraltet.","share.consent.saving":"Wird gespeichert…","toast.share_consent_on":"Leistungsfenster aktiviert. Die Vorschau neu erstellen, um es einzubeziehen.","toast.share_consent_off":"Leistungsfenster deaktiviert. Die Vorschau neu erstellen, um sie zu aktualisieren.","share.cat.heading":"Kategorien","share.cat.body":"Jedes Gerät und jeder Kandidat in der Datei trägt eine Kategorie und sonst nichts, was ihn kennzeichnet. Namen erscheinen nur auf dieser Seite und nie in der Datei.","share.cat.summary":"{auto} automatisch vorgeschlagen, {user} manuell gesetzt","share.cat.unknown.one":"1 Eintrag hat noch keine Kategorie. Unten eine wählen oder auf „Unbekannt“ belassen.","share.cat.unknown.other":"{n} Einträge haben noch keine Kategorie. Unten eine wählen oder auf „Unbekannt“ belassen.","share.kind.device":"Gerät","share.kind.candidate":"Kandidat","share.catsrc.llm":"Automatisch vorgeschlagen","share.catsrc.user":"Manuell gesetzt","share.cat.select_aria":"Kategorie für „{name}“","share.cat.confirm":"Bestätigen","share.cat.confirm_aria":"Kategorie „{category}“ für „{name}“ bestätigen","share.cat.saving":"Wird gespeichert…","toast.share_category":"Kategorie für „{name}“ auf {category} gesetzt. Die Vorschau neu erstellen, um sie einzubeziehen.","share.category.oven":"Backofen","share.category.hob":"Kochfeld","share.category.kettle":"Wasserkocher","share.category.dryer":"Wäschetrockner","share.category.water_heater":"Warmwasserbereiter","share.category.dishwasher":"Geschirrspüler","share.category.washer":"Waschmaschine","share.category.ev_charger":"E-Auto-Ladegerät","share.category.heat_pump":"Wärmepumpe","share.category.aircon":"Klimaanlage","share.category.heater":"Heizgerät","share.category.other_resistive":"Sonstige ohmsche Last","share.category.other_motor":"Sonstige Motorlast","share.category.other":"Sonstiges","share.category.unknown":"Unbekannt","share.category.unrecognised":"Nicht erkannt ({code})","share.preview.heading":"Dateivorschau","share.preview.body":"Die Vorschau erstellen, um zu sehen, was die Datei enthält, wie groß jeder Teil ist und wie ihr SHA-256 lautet. Sie wird im Hintergrund mit niedriger Priorität erstellt.","share.build.cta":"Vorschau erstellen","share.build.rebuild":"Vorschau neu erstellen","share.build.pending":"Vorschau wird erstellt…","share.build.status":"Die Vorschau wird erstellt. Auf kleiner Hardware kann das dauern.","share.build.done":"Vorschau fertig.","toast.share_built":"Vorschau fertig: {size}.","share.table.heading":"Inhalt","share.col.section":"Abschnitt","share.col.count":"Einträge","share.col.size":"Größe","share.sec.signatures":"Signaturen und Fingerabdrücke","share.sec.traces":"Verläufe und Aufnahmen","share.sec.validation":"Validierungsergebnisse","share.sec.window":"Leistungsfenster","share.sec.unknown":"Anderer Abschnitt ({id})","share.count.devices.one":"1 Gerät","share.count.devices.other":"{n} Geräte","share.count.candidates.one":"1 Kandidat","share.count.candidates.other":"{n} Kandidaten","share.count.runs.one":"1 Lauf","share.count.runs.other":"{n} Läufe","share.count.results.one":"1 Ergebnis","share.count.results.other":"{n} Ergebnisse","share.count.values.one":"1 Wert","share.count.values.other":"{n} Werte","share.size_note":"Die Größen der Abschnitte gelten vor der Komprimierung.","share.hour_notice":"Jeder Lauf in der Datei trägt die lokale Tagesstunde (0 bis 23), zu der er begann, und jedes Gerät und jeder Kandidat trägt die Verteilung seiner Läufe auf die 24 Stunden und die 7 Wochentage. Es gibt keine Datumsangaben, keinen Wochentag pro Lauf und keine Zeitzone. Dieses Zeitmuster hilft dem Modell zu lernen, wann Geräte benutzt werden, und macht die Datei leichter einem Haushalt zuordenbar.","share.window_note":"Das Leistungsfenster verwendet Zeiten relativ zu seinem eigenen Beginn. Tagesmuster lassen sich aus den Werten weiterhin ablesen.","share.total":"Dateigröße (komprimiert)","share.total_value":"{size} (Grenze {limit})","share.sha":"SHA-256","share.sha.copy":"SHA-256 kopieren","toast.share_sha_copied":"SHA-256 kopiert.","toast.share_sha_copy_failed":"Kopieren nicht möglich. Der SHA-256 ist markiert; manuell kopieren.","share.stale.title":"Vorschau veraltet","share.stale.consent":"Die Einstellung für das Leistungsfenster hat sich seit dem Erstellen dieser Vorschau geändert. Neu erstellen, um die resultierende Datei zu sehen.","share.stale.category":"Eine Kategorie hat sich seit dem Erstellen dieser Vorschau geändert. Neu erstellen, um die resultierende Datei zu sehen.","share.stale.data":"Das Profil hat sich seit dem Erstellen dieser Vorschau geändert. Neu erstellen, um die aktuelle Datei zu sehen.","share.stale.expired":"Diese Vorschau ist nicht mehr auf diesem Gerät gespeichert. Neu erstellen, um sie erneut zu erzeugen.","share.stale.unknown":"Diese Vorschau ist veraltet ({code}). Neu erstellen.","share.stale.figures":"Die Angaben oben stammen vom letzten Erstellen.","share.dl.cta":"Datei herunterladen","share.dl.pending":"Download wird vorbereitet…","share.dl.note":"Speichert {file} auf diesem Gerät. Das Herunterladen sendet nichts.","share.dl.reason.none":"Zuerst eine Vorschau erstellen.","share.dl.reason.building":"Warten, bis die Vorschau erstellt ist.","share.dl.reason.stale":"Zuerst die Vorschau neu erstellen.","toast.share_downloaded":"Download gestartet: {file}","share.empty.heading":"Noch nichts zu teilen","share.empty.body":"Ein Profil braucht mindestens einen gelernten Kandidaten oder ein bestätigtes Gerät. Lernen ausführen oder einen Kandidaten bestätigen und dann zurückkehren.","share.error.heading":"Die Teilen-Seite konnte nicht geladen werden","share.error.body":"Die Seite konnte nicht aus Home Assistant gelesen werden. Die Verbindung prüfen und erneut versuchen.","share.forbidden.body":"Nur Administratoren können ein Profil teilen.","banner.share_already_running":"Ein anderer PowerGuesser-Auftrag läuft. Erneut versuchen, wenn er beendet ist.","banner.share_too_large":"Das Profil ist größer als die Grenze von {limit}, daher wurde keine Datei erstellt. Es wurde nichts gekürzt, damit es passt.","banner.share_empty":"Es gibt noch nichts zu teilen.","banner.share_failed":"Das Erstellen der Vorschau ist fehlgeschlagen ({code}). Erneut versuchen; Details stehen im Home-Assistant-Protokoll.","banner.share_corrupt":"Die Datei stimmte nicht mit der Vorschau überein und wurde nicht gespeichert. Die Vorschau neu erstellen.","banner.share_conflict":"Ein Gerät oder Kandidat hat sich während der Bearbeitung geändert. Neu laden und erneut versuchen.","banner.share_reload":"Neu laden","share.priv.heading":"Wie die Daten verwendet werden","share.priv.lead":"Dies vor dem Hochladen lesen. Es fasst zusammen, was mit der Datei geschieht; das vollständige Datenschutzdokument ist unten verlinkt.","share.priv.controller.term":"Verantwortlicher","share.priv.controller":"{name}, {address}. Kontakt: {mailbox}","share.priv.purpose.term":"Zweck","share.priv.purpose":"Verbesserung der Geräteerkennung von PowerGuesser, einschließlich des Trainings von Modellen. Sonst nichts.","share.priv.data.term":"Was gesendet wird","share.priv.data":"Die Datei aus der Vorschau oben: Signaturen, Verläufe und Validierungsergebnisse, die lokale Tagesstunde jedes Laufs und die Verteilung der Läufe auf die 24 Stunden und die 7 Wochentage. Sie enthält keine Namen, Datumsangaben oder Zeitzone. Das Zeitmuster macht die Datei leichter einem Haushalt zuordenbar. Ist das Leistungsfenster aktiviert, enthält die Datei auch dieses Fenster. Beim Hochladen werden außerdem, getrennt von der Datei, eine zufällige Freigabe-ID, der SHA-256 der Datei und die Version des Dateiformats gesendet.","share.priv.recipient.term":"Empfänger","share.priv.recipient":"Der PowerGuesser-Sammelserver unter {host}, betrieben vom Verantwortlichen. Dateien werden privat gespeichert und nie roh veröffentlicht.","share.priv.country.term":"Gehostet in","share.priv.country":"{country} (Europäische Union)","share.priv.conn.term":"Verbindungsdaten","share.priv.conn":"Die Anwendung des Sammelservers protokolliert keine IP-Adressen. Der vorgeschaltete Reverse-Proxy speichert IP-Adressen höchstens 5 Tage zur Missbrauchsabwehr und löscht sie dann automatisch.","share.priv.retention.term":"Speicherdauer","share.priv.retention":"Jede Datei wird 24 Monate nach Eingang automatisch gelöscht. Bereits damit trainierte Modelle bleiben davon unberührt.","share.priv.rights.term":"Rechte","share.priv.rights":"Die Einwilligung kann jederzeit auf dieser Seite widerrufen werden. Beim Verantwortlichen kann Auskunft verlangt werden, und eine Beschwerde bei einer Datenschutzaufsichtsbehörde ist möglich.","share.priv.deletion.term":"Entfernung auf Anfrage","share.priv.deletion":"Dateien lassen sich nicht über dieses Panel löschen. Die Entfernung kann per E-Mail an {mailbox} beantragt werden, unter Angabe der ersten 8 Zeichen der Freigabe-ID. Nach dem Widerruf der Einwilligung zeigt dieses Gerät die ID nicht mehr an; sie daher vorher notieren, falls eine Entfernung gewünscht sein könnte. Ohne Antrag bleiben die Dateien bis zum Ablauf gespeichert.","share.priv.basis.term":"Rechtsgrundlage","share.priv.basis":"Die Einwilligung (Art. 6 Abs. 1 lit. a DSGVO).","share.priv.link":"Das vollständige Datenschutzdokument lesen (öffnet in neuem Tab)","share.upload.heading":"Zum PowerGuesser-Projekt hochladen","share.upload.off.body":"Das Hochladen ist aus. Ohne Einwilligung unten verlässt nichts dieses Gerät.","share.upload.dest":"Dateien werden über HTTPS an {host} gesendet und an keine andere Stelle.","share.upload.scope.on":"Die Datei enthält das Leistungsfenster (oben aktiviert).","share.upload.scope.off":"Die Datei enthält das Leistungsfenster nicht (oben deaktiviert).","share.upload.tick":"Ich bin berechtigt, die Daten dieses Haushalts zu teilen, und andere Bewohner sind informiert.","share.upload.consent.cta":"Einwilligung erteilen","share.upload.reconsent.cta":"Erneut einwilligen","share.upload.consent.reason":"Zuerst das Kästchen oben ankreuzen.","share.upload.saving":"Wird gespeichert…","share.upload.withdraw.cta":"Einwilligung widerrufen","share.upload.withdraw.note":"Beendet jedes Hochladen und entfernt die Freigabe-ID von diesem Gerät. Bereits empfangene Dateien bleiben bis zum Ablauf gespeichert, es sei denn, ihre Entfernung wird per E-Mail beantragt; dafür vorher die ersten 8 Zeichen der Freigabe-ID notieren.","share.upload.renew.title":"Hochladen pausiert","share.upload.renew.body":"Die Einwilligung passt nicht mehr zu dem, was gesendet würde. Es wird nichts gesendet, bis erneut eingewilligt wird.","share.upload.renew.endpoint":"Die Adresse des Sammelservers hat sich geändert. Sie lautet jetzt {host}.","share.upload.renew.schema":"Das Dateiformat hat sich geändert.","share.upload.renew.text":"Der Text zur Datennutzung hat sich geändert. Er steht oben.","share.upload.renew.scope_on":"Die Einstellung für das Leistungsfenster hat sich geändert. Dateien würden jetzt das Leistungsfenster enthalten.","share.upload.renew.scope_off":"Die Einstellung für das Leistungsfenster hat sich geändert. Dateien würden das Leistungsfenster nicht mehr enthalten.","share.upload.renew.unknown":"Beim Hochladen hat sich etwas geändert ({code}).","share.consent.upload_note":"Ist das Hochladen aktiv, pausiert eine Änderung dieser Einstellung es, bis erneut eingewilligt wird.","toast.share_consent_on_paused":"Leistungsfenster aktiviert. Das Hochladen ist pausiert, bis erneut eingewilligt wird.","toast.share_consent_off_paused":"Leistungsfenster deaktiviert. Das Hochladen ist pausiert, bis erneut eingewilligt wird.","toast.upload_consented":"Einwilligung gespeichert. Das Hochladen ist aktiv. Bisher wurde nichts gesendet.","toast.upload_withdrawn":"Einwilligung widerrufen. Es wird nichts mehr hochgeladen. Bereits empfangene Dateien bleiben bis zum Ablauf gespeichert.","banner.upload_consent_mismatch":"Der Einwilligungstext auf dieser Seite ist veraltet, daher wurde keine Einwilligung gespeichert. Das Panel neu laden, den Text lesen und erneut einwilligen.","share.upload.now.cta":"Profil jetzt hochladen","share.upload.now.pending":"Wird hochgeladen…","share.upload.now.note":"Sendet die Datei aus der Vorschau oben an {host}. Ihr SHA-256 beginnt mit {sha}.","share.upload.now.status":"Die Datei wird an {host} gesendet.","share.upload.reason.empty":"Es gibt noch nichts hochzuladen.","share.upload.reason.same":"Genau diese Datei ist bereits hochgeladen. Nach einer Änderung des Profils erneut hochladen.","share.upload.schedule.label":"Jede Woche automatisch hochladen","share.upload.schedule.body":"Standardmäßig aus. Wenn aktiviert, erstellt PowerGuesser die Datei einmal pro Woche im Hintergrund, zu einer festen Zeit, die bei der Einwilligung zufällig gewählt wurde, und lädt sie nur hoch, wenn sie sich seit dem letzten Hochladen geändert hat. Ein fehlgeschlagenes Hochladen wird nach 24 Stunden erneut versucht. Nach drei fehlgeschlagenen Versuchen in Folge zeigt Home Assistant unter Reparaturen eine Meldung. Das lässt sich jederzeit deaktivieren.","toast.upload_schedule_on":"Wöchentliches Hochladen aktiviert. Das nächste Hochladen ist für {when} geplant.","toast.upload_schedule_off":"Wöchentliches Hochladen deaktiviert. Es ist kein Hochladen geplant.","share.upload.status.heading":"Status","share.upload.status.state.term":"Hochladen","share.upload.status.state.on":"Aktiv","share.upload.status.state.paused":"Pausiert, bis erneut eingewilligt wird","share.upload.status.attempt.term":"Letzter Versuch","share.upload.status.attempt":"{when}: {outcome}","share.upload.status.never":"Noch nichts hochgeladen","share.upload.status.last.term":"Letztes Hochladen","share.upload.status.next.term":"Nächstes Hochladen","share.upload.status.next.none":"Nicht geplant","share.upload.status.next.paused":"Pausiert","share.upload.status.failures.term":"Fehlgeschlagene Versuche in Folge","share.upload.status.given.term":"Einwilligung erteilt","share.upload.status.scope.term":"Umfang","share.upload.status.scope.on":"Mit Leistungsfenster","share.upload.status.scope.off":"Ohne Leistungsfenster","share.upload.status.host.term":"Sammelserver","share.upload.status.id.term":"Freigabe-ID (erste 8 Zeichen)","share.upload.status.id.hint":"Diese 8 Zeichen angeben, um die Entfernung der Dateien per E-Mail zu beantragen.","share.upload.outcome.ok":"Hochgeladen","share.upload.outcome.skipped_unchanged":"Übersprungen, seit dem letzten Hochladen hat sich nichts geändert","share.upload.outcome.failed":"Fehlgeschlagen ({code})","share.upload.outcome.deferred":"Sammelserver ausgelastet, neuer Versuch folgt","share.upload.outcome.deferred_manual":"Sammelserver ausgelastet, später erneut versuchen","share.upload.outcome.unknown":"Unbekanntes Ergebnis ({code})","toast.upload_done":"{size} an {host} hochgeladen.","toast.upload_deferred":"Der Sammelserver ist ausgelastet. Es wurde nichts hochgeladen. Später erneut versuchen.","banner.upload_failed":"Das Hochladen ist fehlgeschlagen ({code}). Auf diesem Gerät wurde nichts geändert. Erneut versuchen; Details stehen im Home-Assistant-Protokoll.","banner.upload_rejected":"Der Sammelserver hat die Datei nicht angenommen ({code}). Es wurde nichts gespeichert. Details stehen im Home-Assistant-Protokoll.","banner.upload_stale":"Die Vorschau hat sich geändert, bevor sie hochgeladen werden konnte, daher wurde nichts gesendet. Die Vorschau neu erstellen und erneut versuchen.","banner.upload_not_allowed":"Es wurde nichts gesendet: Die Einwilligung zum Hochladen hat sich geändert. Auf der Karte zum Hochladen steht, was zu tun ist.","banner.upload_busy":"Ein Hochladen läuft bereits. Erneut versuchen, wenn es beendet ist.","training.heading":"Training","training.lead":"Ein Lauf sendet Zusammenfassungen der Leistungsdaten an den eingerichteten LLM-Endpunkt und schlägt Geräte zur Prüfung vor. Der Start hier durchläuft dieselben Prüfungen wie die Taste „Learn devices“.","training.row.status":"Status","training.row.next":"Nächster geplanter Lauf","training.row.month_in":"Eingabe-Tokens in diesem Monat","training.row.month_out":"Ausgabe-Tokens in diesem Monat","training.row.stage":"Schritt","training.row.elapsed":"Laufzeit","training.row.run_in":"Eingabe-Tokens, dieser Lauf","training.row.run_out":"Ausgabe-Tokens, dieser Lauf","training.status.idle":"Bereit","training.status.busy":"Belegt","training.status.cancelling":"Wird abgebrochen…","training.stage.prepare":"Daten werden vorbereitet","training.stage.ask":"Das Modell wird befragt, Runde {n}","training.stage.check":"Ergebnisse werden geprüft","training.stage.save":"Kandidaten werden gespeichert","training.stage.final":"Abschlussprüfung","training.val.of":"{used} von {cap}","training.next.off":"Zeitplan ist aus","training.start.cta":"Training starten","training.start.pending":"Wird gestartet…","training.cancel.cta":"Lauf abbrechen","training.cancel.pending":"Wird abgebrochen…","training.reason.busy":"Warten, bis der andere Auftrag beendet ist.","training.refused.no_endpoint":"Es ist kein LLM-Endpunkt eingerichtet, daher wurde nichts gestartet. Einen in der Karte „LLM-Endpunkt“ weiter unten einrichten.","training.refused.no_consent":"Die Weitergabe von Daten an den LLM-Endpunkt wurde noch nicht bestätigt, daher wurde nichts gestartet. Die Zustimmung in der Karte „LLM-Endpunkt“ weiter unten erteilen.","training.refused.insufficient_data.one":"Es liegt noch nicht genug Verlauf vor. Etwa {n} weiterer Tag an Daten wird benötigt.","training.refused.insufficient_data.other":"Es liegt noch nicht genug Verlauf vor. Etwa {n} weitere Tage an Daten werden benötigt.","training.refused.already_running":"Ein anderer Auftrag läuft, daher wurde nichts gestartet. Erneut versuchen, wenn er beendet ist.","training.refused.cap_reached":"Das monatliche Token- oder Kostenlimit ist bereits erreicht, daher wurde nichts gestartet. Die Limits werden zum Monatsbeginn zurückgesetzt oder lassen sich in der Karte „Token- und Kostenlimits“ weiter unten erhöhen.","training.refused.interval_assumed":"Das Messintervall der Zähler ist noch nicht bestimmt, daher wurde nichts gestartet. Das dauert nach der Einrichtung normalerweise einige Minuten; ändert es sich nicht, den Sensor „Effective sample interval“ prüfen.","training.refused.unknown":"Der Lauf konnte nicht gestartet werden ({code}). Es wurde nichts geändert.","training.action.llm":"LLM-Einstellungen öffnen","training.action.consent":"Zustimmung prüfen und erteilen","training.action.budget":"Limits öffnen","training.busy.backfill":"Das Nachtragen des Verlaufs läuft. Der Start ist möglich, sobald es beendet ist.","training.busy.bundle":"Eine Profildatei wird erstellt. Der Start ist möglich, sobald sie fertig ist.","training.busy.validation":"Die Validierung läuft. Der Start ist möglich, sobald sie beendet ist.","training.busy.refit":"Eine Neuanpassung läuft. Der Start ist möglich, sobald sie beendet ist.","training.busy.rescore":"Eine Neubewertung läuft. Der Start ist möglich, sobald sie beendet ist.","training.busy.evidence":"Belege werden aktualisiert. Der Start ist möglich, sobald dies beendet ist.","training.busy.unknown":"Ein anderer Auftrag läuft. Der Start ist möglich, sobald er beendet ist.","training.cancel.title":"Diesen Trainingslauf abbrechen?","training.cancel.body":"Der Lauf wird jetzt beendet, noch nicht gespeicherte Kandidaten werden verworfen. Bereits gesendete Anfragen zählen weiterhin gegen die Token- und Kostenlimits, als Schätzung. Sonst wird nichts geändert.","training.cancel.keep":"Weiterlaufen lassen","training.cancel.error":"Der Lauf konnte nicht abgebrochen werden. Erneut versuchen. ({code})","training.toast.cancelled":"Lauf abgebrochen.","training.toast.cancel_requested":"Abbruch angefordert. Der Lauf stoppt, sobald er startet.","training.toast.nothing_to_cancel":"Es lief kein Lauf.","training.toast.run_ended":"Der Lauf ist beendet: {outcome}.","training.last.heading":"Letzter Lauf","training.last.empty":"Noch kein Lauf. Hier erscheinen Läufe, die hier, mit der Taste „Learn devices“ oder nach Zeitplan gestartet wurden.","training.last.candidates":"Gefundene Kandidaten","training.last.note.failed":"Details stehen im Home-Assistant-Protokoll.","training.last.note.capped":"Ein Token- oder Kostenlimit hat diesen Lauf gestoppt. Die Limits lassen sich in der Karte „Token- und Kostenlimits“ weiter unten erhöhen.","training.last.note.cancelled":"Dieser Lauf wurde abgebrochen. Bereits gesendete Anfragen sind als Schätzung eingerechnet.","training.last.note.interrupted":"Home Assistant wurde während dieses Laufs beendet oder neu gestartet.","training.history.heading":"Frühere Läufe","training.history.error":"Der Verlauf der Läufe konnte nicht geladen werden.","training.history.note":"~ kennzeichnet eine Schätzung. Die Kosten verwenden die eigenen Preise in der eigenen Einheit.","training.col.started":"Gestartet","training.col.duration":"Dauer","training.col.trigger":"Auslöser","training.col.outcome":"Ergebnis","training.col.candidates":"Kandidaten","training.col.tokens":"Tokens","training.col.cost":"Kosten","training.col.cost_aria":"Kosten in der eigenen Preiseinheit","training.when.title":"Gestartet {start}, beendet {end}","training.when.title_open":"Gestartet {start}","training.tokens.title":"Eingabe {in}, Ausgabe {out}","training.tokens.title_est":"Geschätzt. Eingabe {in}, Ausgabe {out}","training.cost.title":"Kosten in der eigenen Preiseinheit","training.cost.title_est":"Geschätzte Kosten in der eigenen Preiseinheit","training.cost.unset":"Beide Preise festlegen, um die Kosten zu sehen.","training.trigger.schedule":"Zeitplan","training.trigger.button":"Taste","training.trigger.service":"Dienst","training.trigger.panel":"Panel","training.outcome.success":"Erfolgreich","training.outcome.failed":"Fehlgeschlagen","training.outcome.capped":"Limit erreicht","training.outcome.cancelled":"Abgebrochen","training.outcome.interrupted":"Unterbrochen","training.validation.heading":"Validierung","training.validation.lead":"Prüft die gelernten Geräte anhand zurückgehaltener Tage und der Steckdosen-Sitzungen. Es wird nichts an das LLM gesendet.","training.validation.none":"Noch kein Validierungsbericht. Die Validierung ausführen, um einen zu erstellen.","training.validation.run":"Validierung ausführen","training.validation.pending":"Wird gestartet…","training.validation.open":"Den vollständigen Bericht öffnen","training.validation.chip.failed":"Lauf fehlgeschlagen","training.validation.failed":"Die letzte Validierung ist fehlgeschlagen ({code}). Der Bericht vom {when} blieb erhalten.","training.validation.failed_nokeep":"Die letzte Validierung ist fehlgeschlagen ({code}). Es gibt keinen früheren Bericht.","training.validation.read_error":"Der Validierungsbericht konnte nicht geladen werden.","training.toast.validation_done":"Validierung abgeschlossen.","training.error.heading":"Training konnte nicht geladen werden","training.forbidden.body":"Nur Administratoren können Trainingsläufe starten oder verfolgen.","settings.heading":"Einstellungen","settings.error.heading":"Einstellungen konnten nicht geladen werden","settings.discard":"Änderungen verwerfen","settings.save.pending":"Wird gespeichert…","settings.stale":"Eine andere Sitzung hat diese Einstellungen geändert, daher wurde nichts gespeichert. Die Eingaben bleiben stehen, bis dieser Bereich neu geladen wird.","settings.stale.action":"Bereich neu laden","settings.stale_key":"Das Feld für den API-Schlüssel wurde geleert. Den Schlüssel nach dem Neuladen erneut eingeben.","settings.refused.invalid_request":"Diese Werte konnten nicht gespeichert werden. Die Felder prüfen und erneut versuchen.","settings.refused.unknown":"Speichern fehlgeschlagen ({code}). Es wurde nichts geändert. Erneut versuchen; schlägt es weiter fehl, das Protokoll von Home Assistant prüfen.","settings.toast.options_saved":"Optionen gespeichert.","settings.options.heading":"Lernoptionen","settings.options.names":"Gerätenamen im Prompt mitsenden","settings.options.names.desc":"Namen und Bereiche gemessener Steckdosen sowie die Bezeichnungen der Aufnahmen werden an den Endpunkt gesendet, um Kandidatenbezeichnungen zu verbessern.","settings.options.guard":"Schutz vor stillem Abschneiden","settings.options.guard.desc":"Bricht den Lauf ab und benachrichtigt, wenn der Endpunkt unplausibel wenige Prompt-Tokens für die Datenmenge meldet.","settings.options.validate":"Nach jedem Lernlauf validieren","settings.options.validate.desc":"Führt nach jedem erfolgreichen Lauf die lokale Validierung mit zurückgehaltenen Tagen aus. Es wird nichts an den Endpunkt gesendet.","settings.options.cta":"Optionen speichern","settings.err.number":"Eine Zahl eingeben.","settings.err.range":"Einen Wert von {min} bis {max} eingeben.","settings.err.time":"Eine gültige Uhrzeit eingeben.","settings.err.choice":"Einen der aufgeführten Werte wählen.","settings.range":"Erlaubt: {min} bis {max}","settings.refused.value_out_of_range":"Einen Wert innerhalb des erlaubten Bereichs eingeben.","settings.refused.cost_limit_needs_prices":"Ein monatliches Kostenlimit benötigt beide Token-Preise. Beide Preise festlegen oder das Limit leeren.","settings.refused.max_tokens_above_run_cap":"Das Maximum pro Aufruf darf nicht höher sein als das Limit für Ausgabe-Tokens pro Lauf. Das Maximum pro Aufruf senken oder das Lauf-Limit erhöhen.","settings.toast.budget_saved":"Limits gespeichert.","settings.budget.heading":"Token- und Kostenlimits","settings.budget.lead":"Die Limits gelten je Lernlauf und je Kalendermonat. Reasoning-Modelle verbrauchen verborgene Tokens innerhalb des Maximums pro Aufruf; schlägt ein Lauf mit abgeschnittener Antwort fehl, den Wert erhöhen.","settings.budget.group.run":"Pro Aufruf und pro Lauf","settings.budget.group.month":"Pro Monat","settings.budget.group.price":"Preise und Kostenlimit (optional)","settings.budget.max_call":"Maximale Antwort-Tokens pro Aufruf","settings.budget.run_in":"Limit für Eingabe-Tokens pro Lauf","settings.budget.run_out":"Limit für Ausgabe-Tokens pro Lauf","settings.budget.month_in":"Limit für Eingabe-Tokens pro Monat","settings.budget.month_out":"Limit für Ausgabe-Tokens pro Monat","settings.budget.price_in":"Preis je 1 Million Eingabe-Tokens","settings.budget.price_out":"Preis je 1 Million Ausgabe-Tokens","settings.budget.limit":"Monatliches Kostenlimit","settings.budget.price.hint":"In der eigenen Preiseinheit. Leer lassen, um den Preis nicht festzulegen.","settings.budget.limit.hint":"Benötigt beide Preise. Leer lassen für kein Kostenlimit.","settings.budget.cta":"Limits speichern","settings.schedule.heading":"Zeitplan","settings.schedule.lead":"Startet einen Lernlauf automatisch. Die Token- und Kostenlimits gelten weiterhin.","settings.schedule.mode":"Automatisches Lernen","settings.schedule.off":"Aus","settings.schedule.weekly":"Wöchentlich","settings.schedule.weekday":"Wochentag","settings.schedule.time":"Uhrzeit","settings.schedule.when_hint":"Wird bei wöchentlichem Zeitplan verwendet.","settings.schedule.tz_hint":"Wird bei wöchentlichem Zeitplan verwendet, in der Zeitzone von Home Assistant ({tz}).","settings.schedule.cta":"Zeitplan speichern","settings.toast.schedule_saved":"Zeitplan gespeichert.","settings.llm.heading":"LLM-Endpunkt","settings.llm.lead":"Beim Lernen schlägt ein Endpunkt mit OpenAI-kompatibler Schnittstelle Geräte vor. Die alltägliche Erkennung bleibt lokal. Beim Speichern läuft ein kurzer Test mit einem festen Prompt, es werden keine Haushaltsdaten gesendet.","settings.llm.row.endpoint":"Gespeicherter Endpunkt","settings.llm.row.tested":"Letzter erfolgreicher Test","settings.llm.none":"Nicht eingerichtet","settings.llm.untested":"Noch nicht getestet","settings.llm.model_mismatch":"Der Endpunkt hat als {model} geantwortet, nicht als das eingestellte Modell.","settings.llm.base_url":"Basis-URL","settings.llm.base_url.hint":"Die Adresse aus der Dokumentation des Anbieters, ohne chat/completions am Ende. Nennt sie keine Version wie v1beta, wird /v1 ergänzt. Leer lassen, um das Lernen auszuschalten.","settings.llm.model":"Modell","settings.llm.model.hint":"Die Modell-ID, die der Endpunkt erwartet.","settings.llm.key":"API-Schlüssel","settings.llm.key.set":"Schlüssel gesetzt","settings.llm.key.not_set":"Kein Schlüssel gesetzt","settings.llm.key.hint":"Wird geheim gespeichert und nie wieder angezeigt. Feld leer lassen, um den gespeicherten Schlüssel zu behalten.","settings.llm.clear_key":"Gespeicherten API-Schlüssel entfernen","settings.llm.clear_key.hint":"Ein oben eingegebener Schlüssel wird trotzdem verwendet.","settings.llm.cta":"Speichern und testen","settings.llm.pending":"Wird getestet…","settings.llm.testing":"Der Endpunkt wird getestet. Das kann einige Minuten dauern.","settings.toast.llm_saved":"Endpunkt gespeichert und getestet.","settings.llm.cta_remove":"Endpunkt entfernen","settings.llm.pending_remove":"Wird entfernt…","settings.llm.remove_notice":"Speichern mit leerer Adresse entfernt Endpunkt, Modell und gespeicherten API-Schlüssel und damit die für diesen Endpunkt erteilte Zustimmung.","settings.llm.retype_key":"Das Feld für den API-Schlüssel wurde aus Sicherheitsgründen geleert. Den Schlüssel vor dem nächsten Test erneut eingeben.","settings.toast.llm_removed":"Endpunkt entfernt.","settings.refused.invalid_url":"Eine http- oder https-Adresse ohne Benutzername, Passwort, Abfrage oder Fragment eingeben.","settings.refused.model_required":"Die Modell-ID eingeben.","settings.refused.invalid_auth":"Der Endpunkt hat den API-Schlüssel abgelehnt. Es wurde nichts gespeichert. Einen gültigen Schlüssel eingeben und erneut testen.","settings.refused.cannot_connect":"Der Endpunkt war nicht erreichbar. Es wurde nichts gespeichert. Die Adresse prüfen und sicherstellen, dass der Endpunkt läuft, dann erneut versuchen.","settings.refused.model_unusable":"Das Modell hat mit keiner unterstützten Methode gültige strukturierte Ausgabe geliefert. Es wurde nichts gespeichert. Die Modell-ID prüfen oder ein Modell mit Unterstützung für strukturierte Ausgabe wählen, dann erneut testen.","settings.refused.already_running":"Ein Test dieser Endpunkt-Einstellungen läuft bereits. Abwarten und dann erneut versuchen.","settings.llm.job_conflict":"Die Endpunkt-Einstellungen wurden während des Tests an anderer Stelle geändert, daher wurde nichts gespeichert. Die Eingaben bleiben stehen, bis dieser Bereich neu geladen wird.","settings.llm.consent_again_origin":"Ein anderes Schema, ein anderer Host oder Port fragt vor dem nächsten Lernlauf erneut nach der Zustimmung.","settings.toast.consent_granted":"Zustimmung erteilt.","settings.options.consent_again":"Speichern führt dazu, dass vor dem nächsten Lernlauf erneut nach der Zustimmung gefragt wird.","settings.consent.heading":"Zustimmung zum Senden von Daten","settings.consent.none":"Zuerst einen Endpunkt einrichten und testen. Die Zustimmung bezieht sich auf den gespeicherten Endpunkt.","settings.consent.chip.needed":"Nicht erteilt","settings.consent.chip.granted":"Erteilt","settings.consent.lead":"Beim Lernen werden Zusammenfassungen der Leistungsdaten des Haushalts an diesen Endpunkt gesendet:","settings.consent.granted":"Die Zustimmung für diesen Endpunkt und diese Einstellung zu Gerätenamen liegt vor.","settings.consent.row.endpoint":"Endpunkt","settings.consent.row.location":"Standort","settings.consent.local":"Lokales Netzwerk","settings.consent.remote":"Extern","settings.consent.row.transport":"Übertragung","settings.consent.https":"https","settings.consent.http":"http, unverschlüsselt","settings.consent.row.model":"Modell","settings.consent.row.names":"Gerätenamen","settings.consent.names_in":"Enthalten","settings.consent.names_out":"Nicht enthalten","settings.consent.row.size":"Erste Anfrage","settings.consent.size":"Etwa {bytes} Byte, bis zu etwa {tokens} Tokens (Schätzung)","settings.consent.sent.1":"Statistiken je Gruppe ähnlicher Leistungssprünge: Sprunghöhe, Dauer, Zählungen nach Tageszeit und Wochentag, Energieanteil.","settings.consent.sent.2":"Referenzsitzungen von Geräten, die bereits einen eigenen Leistungsmesser haben.","settings.consent.sent.3":"Zu jeder Aufnahme: Sprunghöhe, Dauer, Energie, Tageszeit und Wochentag. Die Bezeichnung der Aufnahme nur, wenn Gerätenamen enthalten sind.","settings.consent.sent.4":"In Verfeinerungsrunden: wie gut jedes vorgeschlagene Gerät den Trainingszeitraum erklärt hat.","settings.consent.not_sent":"Keine Rohwerte, keine Zeitstempel, keine Entitäts-IDs.","settings.consent.masked":"Ein Lernlauf kann einen maskierten Validierungsdurchlauf enthalten: dieselbe Art von Zusammenfassungen, nur zur Messung der Genauigkeit auf dieser Installation.","settings.consent.provider":"Der Anbieter darf Anfragen gemäß den eigenen Bedingungen speichern.","settings.consent.ask_again":"Eine Änderung von Schema, Host oder Port des Endpunkts oder der Einstellung zu Gerätenamen führt zu einer erneuten Nachfrage.","settings.consent.grant":"Zustimmung erteilen","settings.consent.pending":"Wird erteilt…","settings.consent.dirty_reason":"Zuerst die Änderungen am Endpunkt speichern oder verwerfen, damit die Zustimmung zum gespeicherten Endpunkt passt.","settings.consent.refused.endpoint_changed":"Der Endpunkt oder die Einstellung zu Gerätenamen hat sich geändert. Die Angaben oben sind aktualisiert; prüfen und erneut erteilen.","settings.refused.endpoint_changed":"Der Endpunkt oder die Einstellung zu Gerätenamen hat sich geändert. Die Angaben oben sind aktualisiert; prüfen und erneut erteilen.","settings.choices.truncated":"Die Liste ist gekürzt; nicht jeder Sensor wird angezeigt. Für einen anderen „Anderer Sensor“ wählen und seine Entitäts-ID eingeben.","settings.choices.other":"Anderer Sensor (Entitäts-ID eingeben)","settings.choices.entity_id":"Entitäts-ID","settings.choices.entity_id.hint":"Die Entitäts-ID eines Leistungssensors, der nicht in der Liste steht.","settings.err.entity_id":"Eine Entitäts-ID eingeben.","settings.refused.not_power_sensor":"Das ist kein Leistungssensor. Die Entitäts-ID eines Sensors mit der Geräteklasse Leistung eingeben oder einen aus der Liste wählen.","settings.refused.duplicate_phase":"Derselbe Sensor ist mehreren Phasen zugeordnet. Für jede Phase einen anderen Sensor wählen oder die überzähligen auf „Nicht zugeordnet“ setzen.","settings.refused.phase_self_reference":"Eigene Sensoren von PowerGuesser lassen sich nicht als Phasenleistung verwenden. Stattdessen einen Sensor wählen, der eine Netzphase misst.","settings.refused.phase_is_source":"Dieser Sensor ist bereits eine Quelle oder ein gemessenes Gerät im Energie-Dashboard. Stattdessen einen Sensor wählen, der eine einzelne Netzphase misst.","settings.phases.heading":"Leistung je Phase","settings.phases.lead":"Meldet der Zähler die Wirkleistung einzelner Netzphasen, lassen sich eine bis drei davon zuordnen, um Daten je Phase aufzuzeichnen. Brutto- und Restleistung basieren in jedem Fall auf der Gesamtleistung.","settings.phases.l1":"Leistung Phase L1","settings.phases.l2":"Leistung Phase L2","settings.phases.l3":"Leistung Phase L3","settings.phases.none":"Nicht zugeordnet","settings.phases.not_in_list":"{id} (nicht in der Liste)","settings.phases.list_hint":"Es werden nur Leistungssensoren aufgelistet.","settings.phases.grid_sensors":"Leistungssensoren am Gerät des Netzzählers: {sensors}","settings.phases.grid_sensors_none":"Leistungssensoren am Gerät des Netzzählers: keine gefunden","settings.phases.invert":"Phasenvorzeichen umkehren","settings.phases.invert.desc":"Einschalten, wenn die Phasensensoren das umgekehrte Vorzeichen der Netzleistung melden.","settings.phases.check.title":"Phasenprüfung","settings.phases.check.ok":"Die zugeordneten Phasen ergeben zusammen {phase} W; die Netzleistung beträgt {grid} W.","settings.phases.check.inverted":"Die zugeordneten Phasen ergeben zusammen {phase} W, die Netzleistung beträgt {grid} W. Das sieht nach dem umgekehrten Vorzeichen aus; das Umkehren des Phasenvorzeichens erwägen.","settings.phases.check.mismatch":"Die zugeordneten Phasen ergeben zusammen {phase} W, die Netzleistung beträgt {grid} W. Eine Abweichung ist direkt nach einer Laständerung oder bei nur teilweise zugeordneten Phasen zu erwarten. Speichern ist in jedem Fall möglich.","settings.phases.check.skipped":"Noch kein Vergleich. Dafür sind mindestens eine zugeordnete Phase und ein aktueller Netzwert nötig.","settings.phases.check.checking":"Wird geprüft…","settings.phases.check.error":"Die Prüfung konnte nicht ausgeführt werden ({code}). Speichern ist trotzdem möglich.","settings.phases.check.again":"Erneut prüfen","settings.phases.clear_notice":"Speichern ohne zugeordnete Phase entfernt die Zuordnung und die Einstellung zum Vorzeichen.","settings.phases.cta":"Phasen speichern","settings.toast.phases_saved":"Phasenzuordnung gespeichert.","settings.sessions.heading":"Steckdosen-Sitzungen","settings.sessions.lead":"Eine Sitzung verwendet den Leistungssensor einer Steckdose als Referenzmessung für einen Kandidaten oder ein Gerät.","settings.sessions.active.heading":"Laufende Sitzungen","settings.sessions.active.empty":"Keine Sitzung läuft.","settings.sessions.started":"Gestartet {when}","settings.sessions.ends":"Geplantes Ende {when}","settings.sessions.target_gone":"Ein Ziel, das nicht mehr existiert","settings.sessions.start.heading":"Sitzung starten","settings.sessions.plug":"Leistungssensor der Steckdose","settings.sessions.target":"Gemessen für","settings.sessions.group.candidates":"Kandidaten","settings.sessions.group.devices":"Bestätigte Geräte","settings.sessions.pick":"Auswählen…","settings.sessions.end_at":"Geplantes Ende (optional)","settings.sessions.end.hint":"Datum und Uhrzeit in der Zeitzone von Home Assistant ({tz}). Leer lassen, um die Sitzung von Hand zu beenden.","settings.sessions.cta":"Sitzung starten","settings.sessions.cta.pending":"Wird gestartet…","settings.sessions.reason_pick":"Zuerst einen Leistungssensor und ein Ziel wählen.","settings.toast.session_started":"Sitzung gestartet.","settings.refused.plug_self_reference":"Eigene Sensoren von PowerGuesser lassen sich nicht als Steckdose verwenden. Stattdessen den Leistungssensor einer Steckdose wählen.","settings.refused.plug_is_source":"Dieser Sensor ist bereits eine Quelle oder ein gemessenes Gerät im Energie-Dashboard und würde doppelt abgezogen. Den Leistungssensor einer anderen Steckdose wählen.","settings.refused.plug_in_session":"Diese Steckdose wird bereits von einer laufenden Sitzung verwendet. Zuerst diese Sitzung beenden.","settings.refused.target_gone":"Das verweist auf nichts mehr. Erneut auswählen.","settings.refused.end_date_past":"Das geplante Ende muss in der Zukunft liegen. Einen späteren Zeitpunkt wählen oder das Feld leer lassen.","settings.sessions.end":"Sitzung beenden","settings.sessions.end.pending":"Wird beendet…","settings.sessions.end_aria":"Sitzung für {target} beenden","settings.sessions.history.heading":"Frühere Sitzungen","settings.sessions.history.empty":"Keine früheren Sitzungen.","settings.sessions.range":"{start} bis {end}","settings.sessions.truncated":"Es werden nur die neuesten Sitzungen angezeigt.","settings.sessions.reason.user":"Von Hand beendet","settings.sessions.reason.end_date":"Geplantes Ende erreicht","settings.sessions.reason.plug_metered":"Steckdose wurde zur Leistungsquelle","settings.sessions.reason.other":"Beendet","settings.sessions.end_gone":"Diese Sitzung war bereits beendet, daher wurde die Liste neu geladen.","settings.toast.session_ended":"Sitzung beendet."};var ml={en:dt,de:Li};function ct(s){if(!s)return"en";let n=s.toLowerCase();return n==="de"||n.startsWith("de-")||n.startsWith("de_")?"de":"en"}function fl(s,n){return n?s.replace(/\{(\w+)\}/g,(e,t)=>{let r=n[t];return r===void 0?e:String(r)}):s}function i(s,n,e){let r=ml[s][n]??dt[n]??n;return fl(r,e)}function L(s,n,e,t){let r=new Intl.PluralRules(s).select(e),a=`${n}.${r}`,l=a in dt?a:`${n}.other`;return i(s,l,{...t,n:e})}function Ci(s){try{return new URL(s,import.meta.url).searchParams.get("v")}catch{return null}}function Ti(s,n){return s.api_version!==n.apiVersion?!0:n.bundleHash&&s.bundle_hash?n.bundleHash!==s.bundle_hash:!1}function sn(s,n){let e=new Intl.DateTimeFormat("en-US",{timeZone:s,hourCycle:"h23",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"}).formatToParts(new Date(n)),t={};for(let l of e)l.type!=="literal"&&(t[l.type]=l.value);let r=Date.UTC(Number(t.year),Number(t.month)-1,Number(t.day),Number(t.hour),Number(t.minute),Number(t.second)),a=Math.floor(n/1e3)*1e3;return r-a}function an(s,n){let e=new Intl.DateTimeFormat("en-US",{timeZone:n,hourCycle:"h23",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"}).formatToParts(new Date(s)),t={};for(let r of e)r.type!=="literal"&&(t[r.type]=r.value);return Date.UTC(Number(t.year),Number(t.month)-1,Number(t.day),Number(t.hour),Number(t.minute),Number(t.second))}var vl=/^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:Z)?$/;function on(s,n){let e=vl.exec(s.trim());if(e===null)return[];let[,t,r,a,l,c,u]=e,p=Date.UTC(Number(t),Number(r)-1,Number(a),Number(l),Number(c),Number(u??"0")),f=new Set([sn(n,p-432e5),sn(n,p+432e5),sn(n,p)]),_=[];for(let y of f){let k=p-y;an(k,n)===p&&!_.includes(k)&&_.push(k)}return _.sort((y,k)=>y-k)}function _l(s,n){let e=on(s,n);return e.length===1?{kind:"ok",ms:e[0]}:e.length>1?{kind:"ambiguous",ms:null}:{kind:"nonexistent",ms:null}}function bl(s,n){let e=new Intl.DateTimeFormat("en-US",{timeZone:n,hourCycle:"h23",hour:"2-digit",minute:"2-digit"}).formatToParts(new Date(s)),t={};for(let r of e)r.type!=="literal"&&(t[r.type]=r.value);return{hour:Number(t.hour),minute:Number(t.minute)}}function Di(s,n){let{hour:e,minute:t}=bl(s,n);return e===0&&t===0}function qe(s,n){if(s==null||Number.isNaN(Number(s)))return null;let e={};for(let t of new Intl.DateTimeFormat("en-US",{timeZone:n,hourCycle:"h23",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",second:"2-digit"}).formatToParts(new Date(Number(s))))t.type!=="literal"&&(e[t.type]=t.value);return`${e.year}-${e.month}-${e.day}T${e.hour}:${e.minute}:${e.second}`}function Be(s,n,e,t){let r=Math.max(1,Math.round(t))*6e4,a=an(s,e),l=an(n,e),c=[],u=Math.ceil(a/r)*r;for(;u<=l;u+=r){let p=new Date(u),f=`${String(p.getUTCFullYear()).padStart(4,"0")}-${String(p.getUTCMonth()+1).padStart(2,"0")}-${String(p.getUTCDate()).padStart(2,"0")}T${String(p.getUTCHours()).padStart(2,"0")}:${String(p.getUTCMinutes()).padStart(2,"0")}`,_=_l(f,e);_.ms!==null&&c.push(_.ms)}return c}var Me=[1,2,5,10,15,30,60,120,180,360],wl=42;function ln(s,n){if(n<=0||s<=0)return Me[Me.length-1];for(let e of Me)if(s*e*6e4/n>=wl)return e;return Me[Me.length-1]}var He=3e4,yl=8;function Ke(s,n=He){return Math.round(s/n)*n}function dn(s,n,e){let t=e.to-e.from;return n<=0?e.from:e.from+s/n*t}function be(s,n,e){let t=e.to-e.from;return t<=0?0:(s-e.from)/t*n}function Pi(s,n,e,t){if(Math.abs(n-s)<yl)return null;let r=Math.max(t.from,Math.min(t.to,Ke(dn(s,e,t)))),a=Math.max(t.from,Math.min(t.to,Ke(dn(n,e,t)))),l=Math.min(r,a),c=Math.max(r,a);return{start:{ms:l,typed:null},end:{ms:c,typed:null}}}function Ve(s,n,e,t){let r=Ke(e);if(n==="start"){let c=s.end.ms===null?t.to:s.end.ms-He;return{start:{ms:Math.max(t.from,Math.min(r,c)),typed:null},end:s.end}}let a=s.start.ms===null?t.from:s.start.ms+He,l=Math.min(t.to,Math.max(r,a));return{start:s.start,end:{ms:l,typed:null}}}function Ai(s,n,e,t,r){return Ve(s,n,dn(e,t,r),r)}function zi(s,n,e){if(s===null||s.start.ms===null||s.end.ms===null)return null;let t=be(s.start.ms,n,e),r=be(s.end.ms,n,e);return{x:Math.min(t,r),w:Math.abs(r-t),startX:t,endX:r}}function Mi(s,n,e,t,r){let a=e==="start"?t.start:t.end;if(a.ms===null)return t;let l=n?10*He:He;switch(s){case"ArrowLeft":return Ve(t,e,a.ms-l,r);case"ArrowRight":return Ve(t,e,a.ms+l,r);case"Home":return Ve(t,e,r.from,r);case"End":return Ve(t,e,r.to,r);default:return t}}function qi(s,n){let e=s.trim();if(e==="")return{ms:null,typed:""};let t=on(e,n);if(t.length===0)return{ms:null,typed:e};if(t.length>1)return{ms:Ke(t[0]),typed:e};let r=Ke(t[0]);return{ms:r,typed:qe(r,n)??e}}function Ne(s){return s.typed!==null?s.typed:s.ms===null?"":new Date(s.ms).toISOString()}function Bi(s){return s.start.ms===null||s.end.ms===null?null:s.end.ms-s.start.ms}function Vi(s,n){let e=s.start.ms,t=s.end.ms;if(e===null||t===null)return null;let r=n.to-n.from;return e<n.from?e+r:t>n.to?t:null}function Hi(s){return s.callWS({type:"powerguesser/info"})}function Ki(s,n,e){return s.callWS({type:"powerguesser/compare",a:n,b:e})}function Ni(s){return s.callWS({type:"powerguesser/devices/list"})}function Ui(s,n){return s.callWS({type:"powerguesser/devices/detail",uuid:n})}function Oi(s,n,e){return s.callWS({type:"powerguesser/devices/proposal/accept",uuid:n,expect:e})}function Ii(s,n,e){return s.callWS({type:"powerguesser/devices/proposal/discard",uuid:n,expect:e})}function cn(s,n,e,t){return s.callWS({type:"powerguesser/devices/merge/start",uuid:n,expect_v:e,sources:t.map(r=>({signature_id:r.signature_id,expect:r.expect}))})}function Fi(s,n,e){return s.callWS({type:"powerguesser/devices/merge/undo",uuid:n,expect_v:e})}function Wi(s,n,e,t){return s.callWS({type:"powerguesser/devices/rollback",uuid:n,target_v:e,expect_v:t})}function Gi(s,n,e,t){return s.callWS({type:"powerguesser/devices/rename",uuid:n,name:e,expect:t})}function ut(s){return s.callWS({type:"powerguesser/devices/report"})}function ji(s,n,e){return s.callWS({type:"powerguesser/traces",target:n,starts:[...e]})}var kl=["conflict","name_invalid","preview_needs_runs","invalid_request","not_loaded","unauthorized","plug_confirm_required"];function Zi(s){return s.callWS({type:"powerguesser/review/list"})}function Yi(s,n){return s.callWS({type:"powerguesser/review/candidate",signature_id:n})}function Ji(s,n,e,t){return s.callWS({type:"powerguesser/review/confirm",signature_id:n.signature_id,expect:n.expect,name:e,override:t})}function Xi(s,n,e){return s.callWS({type:"powerguesser/review/rename",signature_id:n.signature_id,expect:n.expect,name:e})}function Qi(s,n){return s.callWS({type:"powerguesser/review/dismiss",signature_id:n.signature_id,expect:n.expect})}function un(s,n,e,t){return s.callWS({type:"powerguesser/occurrence/dismiss",target_kind:n.kind,target_id:n.id,start_ms:e,confirm_plug_run:t})}function pn(s,n){return s.callWS({type:"powerguesser/occurrence/restore",tombstone_id:n})}function es(s,n,e){return s.callWS({type:"powerguesser/review/merge",signature_id:n.signature_id,expect:n.expect,sources:e.map(t=>({signature_id:t.signature_id,expect:t.expect}))})}function w(s){if(s&&typeof s=="object"){let n=s.code;if(typeof n=="string"&&n)return n;let e=s.error;if(e&&typeof e.code=="string"&&e.code)return e.code}return"unknown"}function J(s){let n=w(s);return kl.includes(n)?n:"unknown"}function ts(s){return s.callWS({type:"powerguesser/capture/state"})}function ns(s,n,e){return s.callWS({type:"powerguesser/capture/start",target_type:n,target:e})}function rs(s,n){let e={type:"powerguesser/capture/stop"};return n!==void 0&&(e.capture_id=n),s.callWS(e)}function is(s,n){let e={type:"powerguesser/capture/cancel"};return n!==void 0&&(e.capture_id=n),s.callWS(e)}function ss(s,n){return s.callWS({type:"powerguesser/capture/trace",capture_id:n})}function as(s,n){return s.callWS({type:"powerguesser/capture/delete",capture_id:n})}function os(s,n,e,t){return s.callWS({type:"powerguesser/capture/reassign",capture_id:n,target_type:e,target:t})}function ls(s,n,e){let t={type:"powerguesser/capture/residual",range_s:n};return e!==void 0&&(t.end_ms=e),s.callWS(t)}function ds(s,n,e,t){return s.callWS({type:"powerguesser/capture/preview",start:Ne(n.start),end:Ne(n.end),target_type:e,target:t})}function cs(s,n,e,t,r){return s.callWS({type:"powerguesser/capture/create",start:Ne(n.start),end:Ne(n.end),target_type:e,target:t,expect_rise_ms:r.rise_ms,expect_fall_ms:r.fall_ms})}function us(s,n){return s.callWS({type:"powerguesser/backfill/state",uuid:n})}function ps(s,n){return s.callWS({type:"powerguesser/backfill/preview",uuid:n})}function hs(s,n,e,t){return s.callWS({type:"powerguesser/backfill/write",uuid:n,expect:e,acknowledge_estimate:t})}function gs(s,n,e){return s.callWS({type:"powerguesser/backfill/remove",uuid:n,expect:e})}function ms(s,n){return s.callWS({type:"powerguesser/backfill/cancel",uuid:n})}var Ue=["oven","hob","kettle","dryer","water_heater","dishwasher","washer","ev_charger","heat_pump","aircon","heater","other_resistive","other_motor","other","unknown"];function fs(s){return s.callWS({type:"powerguesser/share/state"})}function vs(s){return s.callWS({type:"powerguesser/share/build"})}function _s(s,n){return s.callWS({type:"powerguesser/share/upload_consent",occupants:!0,consent_text_version:n.consent_text_version,schema_version:n.schema_version,host:n.host})}function bs(s){return s.callWS({type:"powerguesser/share/upload_revoke"})}function ws(s,n){return s.callWS({type:"powerguesser/share/upload_now",build_id:n})}function ys(s,n){return s.callWS({type:"powerguesser/share/upload_schedule",enabled:n})}function hn(s){return s.callWS({type:"powerguesser/learning/state"})}function ks(s){return s.callWS({type:"powerguesser/learning/start"})}function xs(s){return s.callWS({type:"powerguesser/learning/cancel"})}function gn(s){return s.callWS({type:"powerguesser/learning/history"})}function $s(s){return s.callWS({type:"powerguesser/validation/run"})}var Ss=["conflict","invalid_request","value_out_of_range","cost_limit_needs_prices","max_tokens_above_run_cap","invalid_url","model_required","invalid_auth","cannot_connect","model_unusable","already_running","endpoint_changed","duplicate_phase","phase_self_reference","phase_is_source","not_power_sensor","plug_self_reference","plug_is_source","plug_in_session","target_gone","end_date_past"];function we(s){return s.callWS({type:"powerguesser/settings/learning/state"})}function Es(s,n,e){return s.callWS({type:"powerguesser/settings/options/save",share_entity_names:n.share_entity_names,truncation_guard:n.truncation_guard,validate_after_learning:n.validate_after_learning,expect:e})}function Rs(s,n,e){return s.callWS({type:"powerguesser/settings/budget/save",max_tokens_per_call:n.max_tokens_per_call,run_input_tokens:n.run_input_tokens,run_output_tokens:n.run_output_tokens,month_input_tokens:n.month_input_tokens,month_output_tokens:n.month_output_tokens,price_input_per_1m:n.price_input_per_1m,price_output_per_1m:n.price_output_per_1m,month_cost_limit:n.month_cost_limit,expect:e})}function Ls(s,n,e){return s.callWS({type:"powerguesser/settings/schedule/save",schedule:n.schedule,schedule_weekday:n.schedule_weekday,schedule_time:n.schedule_time,expect:e})}function Cs(s){return s.callWS({type:"powerguesser/settings/phases/state"})}function Ts(s,n,e){return s.callWS({type:"powerguesser/settings/phases/save",l1:n.l1,l2:n.l2,l3:n.l3,invert:n.invert,expect:e})}function Ds(s,n={}){let e={type:"powerguesser/settings/phases/check"};return n.l1!==void 0&&(e.l1=n.l1),n.l2!==void 0&&(e.l2=n.l2),n.l3!==void 0&&(e.l3=n.l3),s.callWS(e)}function Ps(s){return s.callWS({type:"powerguesser/sessions/state"})}function As(s,n){return s.callWS({type:"powerguesser/sessions/start",plug:n.plug,target:n.target,end:n.end})}function zs(s,n){return s.callWS({type:"powerguesser/sessions/end",session_id:n})}function Oe(s){return s.callWS({type:"powerguesser/settings/llm/state"})}function Ms(s,n,e){let t={type:"powerguesser/settings/llm/save",base_url:n.base_url,model:n.model,expect:e};return n.token!==void 0&&n.token!==""&&(t.token=n.token),n.clear_key===!0&&(t.clear_key=!0),s.callWS(t)}function qs(s,n,e){return s.callWS({type:"powerguesser/settings/consent/grant",endpoint:n,names:e})}function pt(s,n={}){let e={type:"powerguesser/settings/llm/consent_preview"};return n.base_url!==void 0&&(e.base_url=n.base_url),n.share_names!==void 0&&(e.share_names=n.share_names),s.callWS(e)}function Bs(s,n){return s.callWS({type:"powerguesser/share/set_consent",window:n})}function Vs(s,n){return s.callWS({type:"powerguesser/share/set_category",kind:n.kind,target_id:n.id,category:n.category,expect:n.expect})}var xl=/^[0-9a-f]{64}$/;async function Hs(s,n){if(!xl.test(n))return{status:404,blob:null,code:"not_found"};let e="/"+["api","powerguesser","export",n].join("/"),t=await s.fetchWithAuth(e);if(t.status===200)return{status:200,blob:await t.blob(),code:null};let r=null;if(t.status===404||t.status===409)try{let a=await t.json(),l=a!==null&&typeof a=="object"?a.code:void 0;r=typeof l=="string"?l:null}catch{r=null}return{status:t.status,blob:null,code:r}}function ue(s){let n=Math.floor(s);return s-n===.5?n%2===0?n:n+1:Math.round(s)}function $l(s){return s==="de"?",":"."}function Sl(s,n,e){return n.toFixed(e).replace(".",$l(s))}function P(s){if(s==null)return null;let n=Number(s);if(n<60)return"<1 min";let e=ue(n/60);if(e<60)return`${e} min`;let t=Math.floor(e/60),r=e-t*60;return`${t} h ${r} min`}function U(s,n){if(n==null)return null;let e=ue(Number(n));return e>=1e3?`${Sl(s,e/1e3,2)} kWh`:`${e} Wh`}function Fe(s){if(s==null)return null;let n=Number(s),e=ue(n/60);if(e<60)return`${e} min`;let t=ue(n/3600);if(t<48)return`${t} h`;let r=Math.floor(t/24),a=t-r*24;return`${r} d ${a} h`}function ye(s){if(s==null)return null;let n=Number(s);if(Number.isNaN(n))return null;let t=(Math.trunc(n)%1440+1440)%1440,r=String(Math.floor(t/60)).padStart(2,"0"),a=String(t%60).padStart(2,"0");return`${r}:${a}`}function x(s,n,e){if(s==null||Number.isNaN(Number(s)))return null;let t=new Intl.DateTimeFormat(e,{timeZone:n,weekday:"short",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(new Date(Number(s))),r={};for(let a of t)a.type!=="literal"&&(r[a.type]=a.value);return`${r.weekday} ${r.year}-${r.month}-${r.day} ${r.hour}:${r.minute}`}function We(s,n){if(s==null||Number.isNaN(Number(s)))return null;let e=Ie(new Intl.DateTimeFormat("en",{timeZone:n,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date(Number(s))));return`${e.year}-${e.month}-${e.day}`}function O(s,n,e,t){if(s==null||n===null||n===void 0||Number.isNaN(Number(s))||Number.isNaN(Number(n)))return null;let r=new Intl.DateTimeFormat(t,{timeZone:e,weekday:"short",year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}),a=Ie(r.formatToParts(new Date(Number(s)))),l=Ie(r.formatToParts(new Date(Number(n)))),c=`${a.year}-${a.month}-${a.day}`,u=`${l.year}-${l.month}-${l.day}`,p=a.weekday.replace(/\.$/,"");return c===u?`${p} ${c} ${a.hour}:${a.minute} – ${l.hour}:${l.minute}`:`${c} ${a.hour}:${a.minute} – ${u} ${l.hour}:${l.minute}`}function mn(s,n){return n==null||!Number.isFinite(n)?"":new Intl.NumberFormat(s,{useGrouping:!1,maximumFractionDigits:20}).format(Number(n))}function Ks(s){let n=String(s).replace(/[\s\u00a0\u202f]/g,"");if(n==="")return null;let e=n.replace(/,/g,".");if(!/^[+-]?(\d+(\.\d*)?|\.\d+)$/.test(e))return Number.NaN;let t=Number(e);return Number.isFinite(t)?t:Number.NaN}function Ie(s){let n={};for(let e of s)e.type!=="literal"&&(n[e.type]=e.value);return n}function pe(s,n){return n==null?null:new Intl.NumberFormat(s,{minimumFractionDigits:1,maximumFractionDigits:1,useGrouping:!1}).format(Number(n)*100)}function E(s,n,e){return n==null?null:new Intl.NumberFormat(s,{minimumFractionDigits:e,maximumFractionDigits:e,useGrouping:!1}).format(Number(n))}function F(s,n){if(n==null||!Number.isFinite(n))return i(s,"common.na");let e=Number(n),t=(r,a)=>new Intl.NumberFormat(s,{minimumFractionDigits:a,maximumFractionDigits:a,useGrouping:!1}).format(r);return e<1e3?`${t(e,0)} B`:e<1e6?`${t(Math.min(e/1e3,999.9),1)} kB`:`${t(e/1e6,2)} MB`}function Ns(s){if(s==null||!Number.isFinite(s))return null;let n=Math.max(0,Math.floor(Number(s))),e=String(n%60).padStart(2,"0"),t=Math.floor(n/60)%60,r=Math.floor(n/3600);return r>0?`${r}:${String(t).padStart(2,"0")}:${e}`:`${t}:${e}`}function N(s,n){return n==null||!Number.isFinite(n)?null:new Intl.NumberFormat(s,{maximumFractionDigits:0}).format(Number(n))}function Us(s,n){if(n==null||!Number.isFinite(n))return"—";let e=Number(n);return new Intl.NumberFormat(s,{minimumFractionDigits:2,maximumFractionDigits:4,useGrouping:!1}).format(e===0?0:e)}function H(s){return s==null?null:`+${ue(Number(s))} W`}function ht(s,n,e){if(n==null)return null;let t=Number(n);if(Number.isNaN(t))return null;let r=Math.abs(t),a=e(r);return a===null?null:t===0||a===e(0)?a:`${t<0?"−":"+"}${a}`}function ie(s,n){let e=new Intl.DateTimeFormat(s,{weekday:"short",timeZone:"UTC"});return n.map(t=>e.format(new Date(Date.UTC(2024,0,1+(Number(t)||0))))).join(", ")}function q(s,n){if(s==null||Number.isNaN(Number(s)))return null;let e=Ie(new Intl.DateTimeFormat("en",{timeZone:n,hour:"2-digit",minute:"2-digit",second:"2-digit",hourCycle:"h23"}).formatToParts(new Date(Number(s))));return`${e.hour}:${e.minute}:${e.second}`}function gt(s,n,e){if(s==null||Number.isNaN(Number(s)))return null;let t=Ie(new Intl.DateTimeFormat(e,{timeZone:n,weekday:"short",month:"2-digit",day:"2-digit"}).formatToParts(new Date(Number(s))));return`${t.weekday.replace(/\.$/,"")} ${t.month}-${t.day}`}var Is=3e3;function j(s){return s.empty?"empty":s.job?.state==="running"?"building":s.build===null?"none":s.stale===null?"ready":"stale"}function fn(s,n,e){if(s==="building")return{key:"share.build.pending",variant:(e??(n?"ready":"none"))==="ready"?"outlined":"filled"};let t=e??(s==="stale"||s==="ready"?s:"none");return t==="none"?{key:"share.build.cta",variant:"filled"}:{key:"share.build.rebuild",variant:t==="ready"?"outlined":"filled"}}function vn(s,n){return n?null:s==="none"?"share.dl.reason.none":s==="building"?"share.dl.reason.building":s==="stale"?"share.dl.reason.stale":null}function Fs(s,n,e){return(s?.job?.state==="running"||s?.upload?.job?.state==="running")&&n&&e}function _n(s){return s==="already_running"?"banner.share_already_running":s==="too_large"?"banner.share_too_large":s==="empty_profile"?"banner.share_empty":"banner.share_failed"}function Ws(s){switch(s){case"consent":return"share.stale.consent";case"category":return"share.stale.category";case"data":return"share.stale.data";case"expired":return"share.stale.expired";default:return"share.stale.unknown"}}function Gs(s){switch(s){case"signatures":return"share.sec.signatures";case"traces":return"share.sec.traces";case"validation":return"share.sec.validation";case"window":return"share.sec.window";default:return"share.sec.unknown"}}function js(s){if(!/^[0-9a-f]{64}$/.test(s))return[s];let n=[];for(let e=0;e<64;e+=8)n.push(s.slice(e,e+8));return n}function mt(s){return`powerguesser-profile-v1-${s.slice(0,8)}.json.gz`}function ke(s){let n=s.upload;return n.consent===null?"off":s.empty?"empty":n.renewal.length>0?"renewal":"on"}var Os=["endpoint","schema","text","scope"];function Zs(s,n){let e=new Set(s.renewal),t=[];for(let r of Os)if(e.has(r))switch(r){case"endpoint":t.push({key:"share.upload.renew.endpoint",params:{host:s.endpoint_host??""}});break;case"schema":t.push({key:"share.upload.renew.schema",params:{}});break;case"text":t.push({key:"share.upload.renew.text",params:{}});break;case"scope":t.push({key:n?"share.upload.renew.scope_on":"share.upload.renew.scope_off",params:{}});break}for(let r of e)Os.includes(r)||t.push({key:"share.upload.renew.unknown",params:{code:r}});return t}function El(s,n){switch(s){case"ok":return"share.upload.outcome.ok";case"skipped_unchanged":return"share.upload.outcome.skipped_unchanged";case"failed":return"share.upload.outcome.failed";case"deferred":return n?"share.upload.outcome.deferred":"share.upload.outcome.deferred_manual";default:return"share.upload.outcome.unknown"}}function Ys(s){let n=s.consent,e=s.status,t=s.renewal.length>0,r=n?.schedule===!0,a=[{id:"state",term:"share.upload.status.state.term",value:{kind:"text",key:t?"share.upload.status.state.paused":"share.upload.status.state.on"}}];return e===null||e.last_attempt_ms===null?a.push({id:"attempt",term:"share.upload.status.attempt.term",value:{kind:"text",key:"share.upload.status.never"}}):a.push({id:"attempt",term:"share.upload.status.attempt.term",value:{kind:"attempt",ms:e.last_attempt_ms,outcome:El(e.last_outcome,r),code:e.last_code??e.last_outcome??"unknown"}}),e!==null&&(e.last_ok_sha8!==null||e.last_ok_bytes!==null)&&a.push({id:"last",term:"share.upload.status.last.term",value:{kind:"last",bytes:e.last_ok_bytes,sha8:e.last_ok_sha8}}),a.push({id:"next",term:"share.upload.status.next.term",value:t?{kind:"text",key:"share.upload.status.next.paused"}:e!==null&&e.next_at_ms!==null?{kind:"when",ms:e.next_at_ms}:{kind:"text",key:"share.upload.status.next.none"}}),e!==null&&e.failures>=1&&a.push({id:"failures",term:"share.upload.status.failures.term",value:{kind:"count",n:e.failures}}),n!==null&&(a.push({id:"given",term:"share.upload.status.given.term",value:{kind:"when",ms:n.given_at_ms}}),a.push({id:"scope",term:"share.upload.status.scope.term",value:{kind:"text",key:n.scope_window?"share.upload.status.scope.on":"share.upload.status.scope.off"}})),a.push({id:"host",term:"share.upload.status.host.term",value:{kind:"host",host:s.endpoint_host}}),n!==null&&a.push({id:"id",term:"share.upload.status.id.term",value:{kind:"id",id8:n.id8}}),a}function Ge(s,n,e){let t=ke(s),r={rendered:!0,enabled:!1,reasonKey:null,noteKey:null,pending:!1};if(t==="off"||t==="renewal")return{...r,rendered:!1};if(t==="empty")return{...r,reasonKey:"share.upload.reason.empty"};if(s.upload.job?.state==="running")return{...r,noteKey:"share.upload.now.status",pending:!0};let a=vn(n,!1);return a!==null?{...r,reasonKey:a}:s.upload.preview_uploaded?{...r,reasonKey:"share.upload.reason.same"}:{...r,enabled:e,noteKey:"share.upload.now.note"}}function Js(s,n){if(n.job!==null||!s.accepted)return"wait";let e=n.status;return e===null||e.last_attempt_ms===s.prevAttemptMs?"dropped":"settled"}var Rl=["http_400","http_413","http_415","http_422"];function Xs(s,n,e){switch(s.last_outcome){case"ok":return{kind:"toast",key:"toast.upload_done",params:{size:F(e,s.last_ok_bytes),host:n??i(e,"common.na")}};case"deferred":return{kind:"toast",key:"toast.upload_deferred",params:{}};case"skipped_unchanged":return null;case"failed":{let t=s.last_code??"unknown";return{kind:"banner",key:Rl.includes(t)?"banner.upload_rejected":"banner.upload_failed",params:{code:t}}}default:return{kind:"banner",key:"banner.upload_failed",params:{code:s.last_code??s.last_outcome??"unknown"}}}}function Qs(s){switch(s){case"stale_build":return"banner.upload_stale";case"consent_required":return"banner.upload_not_allowed";case"upload_busy":return"banner.upload_busy";case"consent_mismatch":return"banner.upload_consent_mismatch";default:return"banner.upload_failed"}}function ea(s){let n=0,e=0,t=0;for(let r of s)r.category_source==="user"?e+=1:n+=1,r.category==="unknown"&&(t+=1);return{auto:n,user:e,unknown:t}}var Ll="UNSET-OWNER-VALUE",je={controllerName:"rabbIT systems UG (haftungsbeschränkt)",controllerAddress:"Untere Benrather Straße 25, 42697 Solingen, Deutschland",mailbox:"info@rabbit-systems.com",country:"Germany (OVH)"};function xe(s){return s===""||s===Ll?null:s}function ft(s){switch(s){case"invalid_name":return"cap.err.name";case"target_unknown":case"target_ambiguous":return"cap.err.target";case"store_full":return"cap.err.store_full";case"already_open":return"cap.live.busy_elsewhere";case"invalid_window":return"cap.err.invalid_window";case"future_end":return"cap.err.future_end";case"window_too_long":return"cap.err.window_too_long";case"too_short_for_rate":return"cap.err.too_short_for_rate";case"interval_too_coarse":return"cap.err.interval_too_coarse";case"outside_buffer":return"cap.err.outside_buffer";case"across_gap":return"cap.err.across_gap";case"ambiguous_local_time":return"cap.err.ambiguous_local_time";case"nonexistent_local_time":return"cap.err.nonexistent_local_time";default:return null}}function ta(s){switch(s){case"no_off_edge":return"cap.live.failed.no_off_edge";case"no_edge_pair":return"cap.live.failed.no_edge_pair";case"timeout":return"cap.live.failed.timeout";case"restart":return"cap.live.failed.restart";case"metered_or_flat":return"cap.live.failed.metered_or_flat";default:return"cap.live.failed.generic"}}function na(s,n){return s===null?!1:s.kind==="new_device"?n.trim().length>0:!0}function ra(s,n,e){return s==="resolving"&&n&&e}function bn(s,n){let e=s===null?"none":`${s.start.ms??"?"}>${s.start.typed??""}`,t=s===null?"none":`${s.end.ms??"?"}>${s.end.typed??""}`,r=n===null?"none":n.kind==="new_device"?`new:${n.name}`:`${n.kind}:${n.id}`;return`${e}~${t}~${r}`}function ia(s,n){return s!==null&&s!==n}function sa(s,n,e){return e?s===null?"cap.target.hint":n===null||n.start.ms===null||n.end.ms===null?"win.status_none":null:"banner.offline"}function aa(s,n,e,t,r,a){return!(!t||e||n||s===null||s==="none"||r===null||r.kind==="new_device"&&a.trim().length===0)}function oa(s,n){if(n!=null)return J(n)==="conflict"?{kind:"conflict"}:{kind:"error",key:"error.generic",params:{code:w(n)}};if(s===null)return{kind:"error",key:"error.generic",params:{code:"unknown"}};if(s.ok)return{kind:"saved",capture:s.capture};let e=s.refused;if(e.code==="resnap"&&s.preview)return{kind:"resnap",preview:s.preview};let t=ft(e.code);return t!==null?{kind:"error",key:t,params:e.details}:{kind:"error",key:"error.generic",params:{code:e.code}}}function vt(s,n){let e=n?.job??null;if(e===null?s?.running===!0:e.state==="running")return"running";if(n?.preview)return"ready";if(e?.state==="failed")return"failed";if(e?.state==="cancelled")return"cancelled";let r=n?.record??s?.record??null;return r?r.status==="writing"?"writing":"written":"none"}function la(s){return s.day===null||s.days===null?{key:"bkf.progress.starting",params:{}}:{key:"bkf.progress.day",params:{i:s.day,n:s.days}}}function da(s){return s.day===null||s.days===null||s.days<=0?null:s.day/s.days}function ca(s,n,e){return s?.state==="running"&&n&&e}var Cl=["busy","not_confirmed","model_unavailable","entity_missing","not_recorded","no_live_history","already_covered","acknowledge_required","preview_required","nothing_to_write","unit_unsupported","verify_failed","worker_failed","invalid_request"];function _t(s){return Cl.includes(s??"")?`bkf.refused.${s}`:"bkf.refused.invalid_request"}function ua(s,n){return s.row_count===0?"empty":s.unvalidated&&!n?"ack":null}function pa(s,n){let[e,t,r]=s.split("-").map(Number);return new Intl.DateTimeFormat(n,{dateStyle:"medium",timeZone:"UTC"}).format(new Date(Date.UTC(e,t-1,r)))}function $e(s){return s.unvalidated?"dev.chip.unvalidated":s.via==="plug_session"?"dev.chip.validated_session":s.via==="class_holdout"?"dev.chip.validated_class":"dev.chip.unvalidated"}function ha(s){return s.unvalidated===!1&&typeof s.error_pct=="number"?"dev.row.error":"dev.row.no_figure"}var Tl=["match_score_low","edges_refused","validation_error_rising"];function ga(s){return s.detected?{detected:!0,chip:"dev.chip.drift",reasonKey:Tl.includes(s.reason??"")?`drift.reason.${s.reason}`:"drift.reason.unknown",reasonCode:s.reason}:{detected:!1,bodyKey:s.evidence==="sufficient"?"drift.none":"drift.insufficient"}}function Ze(s){return`report.state.${s}`}function bt(s){return`report.${s}`}function ma(s){return s!=="none"}var Dl=["no_shadow_set","grid_mismatch","event_types_mismatch","insufficient_data"];function wt(s,n,e){let r=Dl.includes(n??"")?`report.reason.${n}`:"report.reason.unknown",a={code:n??i(s,"common.na")};return r==="report.reason.insufficient_data"&&(a.min_usable_days=e?.min_usable_days??i(s,"common.na"),a.min_covered_holdout_days=e?.min_covered_holdout_days??i(s,"common.na")),i(s,r,a)}var Pl=4;function Al(s,n){let e=10**n;return Math.round(s*e)/e}function fa(s){let n=typeof s.active_S=="number"?s.active_S:null,e=typeof s.proposed_S=="number"?s.proposed_S:null,t=n===null||e===null?null:Al(e-n,Pl);return{active:n,proposed:e,change:t}}function va(s){return s==="learning"?"prop.source.learning":s==="capture"?"prop.source.capture":s==="merge"?"prop.source.merge":"prop.source.unknown"}function _a(s){return s==="learning_split_val"?"prop.score_note":s==="merge_holdout"?"prop.score_note.merge_holdout":"prop.score_basis_unknown"}function ba(s,n,e,t){let r=We(n,t);if(r===null)return null;let a=We(e,t);return a===null||a===r?r:i(s,"prop.mrg.range",{first:r,last:a})}var zl=["gate_failed","ab_failed","retention_failed","refit_error","discarded","target_gone","run_dismissed","undone","insufficient_data"];function wa(s){return zl.includes(s??"")?`mrg.out.reason.${s}`:"mrg.out.reason.unknown"}var Ml=["confirm","proposal","capture","merge","learning"];function ya(s,n,e,t){let r=[...s??[]].sort((a,l)=>l.v-a.v).map(a=>{let l=Ml.includes(a.source)?`dev.versions.source.${a.source}`:"dev.versions.source.other",c=x(a.accepted_at_ms,t,e)??i(e,"common.na"),u=n!==null&&a.v===n,p=a.merge!==null&&a.merge.rolled_back,f=u?"dev.versions.state.active":p?"dev.versions.state.merge_undone":null,_=u?"dev.versions.rollback_aria_active":p?"dev.versions.rollback_aria_merge_undone":"dev.versions.rollback_aria";return{v:a.v,sourceKey:l,acceptedText:c,stateKey:f,enabled:!u&&!p,ariaKey:_,undoes_merge:a.undoes_merge}});return{rows:r,onlyOne:r.length===1}}function ka(s){return s.ok?{closeDialog:!0,focus:"versions-heading",toastKey:"dev.toast.rolled_back",alertKey:null,code:null}:s.code==="conflict"?{closeDialog:!0,focus:"versions-stale",toastKey:null,alertKey:null,code:"conflict"}:{closeDialog:!1,focus:null,toastKey:null,alertKey:"error.generic",code:s.code}}function xa(s){return s.ok?{closeDialog:!0,fieldError:!1,focus:"rename-open",toastKey:"dev.toast.renamed",banner:!1,alertKey:null,code:null}:s.code==="name_invalid"?{closeDialog:!1,fieldError:!0,focus:null,toastKey:null,banner:!1,alertKey:null,code:"name_invalid"}:s.code==="conflict"?{closeDialog:!0,fieldError:!1,focus:"rename-stale",toastKey:null,banner:!0,alertKey:null,code:"conflict"}:{closeDialog:!1,fieldError:!1,focus:null,toastKey:null,banner:!1,alertKey:"error.generic",code:s.code}}function $a(s,n,e){let t=["review","capture","devices","share","training"],r=t.length-1;if(n==="Home")return t[0];if(n==="End")return t[r];let a=t.indexOf(s);return n==="ArrowRight"?t[(a+(e?-1:1)+t.length)%t.length]:n==="ArrowLeft"?t[(a+(e?1:-1)+t.length)%t.length]:s}function Sa(s,n){return s===!0||n==="always_hidden"}function yt(s){let{rows:n,loading:e,error:t}=s;return t==="unauthorized"?{kind:"forbidden",busy:!1,rows:n??[]}:t==="not_loaded"?{kind:"not_loaded",busy:!1,rows:n??[]}:n===null?e?{kind:"loading",busy:!0,rows:[]}:t?{kind:"error",busy:!1,rows:[]}:{kind:"loading",busy:!0,rows:[]}:{kind:n.length===0?"empty":"populated",busy:e,rows:n}}function wn(s,n){return n&&s.length>0?s[0]:null}function Ea(s){return s==="conflict"?{banner:"conflict"}:{error:{key:"error.generic",code:s}}}function yn(s,n,e){return s!==null&&n.includes(s)?{select:s,backToList:!1}:e?{select:n.length>0?n[0]:null,backToList:!1}:{select:null,backToList:!0}}function Ra(s){if(s===null)return{close:!0,refetch:!0};switch(s){case"conflict":return{close:!0,banner:"conflict"};case"name_invalid":return{close:!1,field:"name.invalid"};case"preview_needs_runs":return{close:!1,showGate:!0};case"not_loaded":return{close:!1,alert:"error.not_loaded"};case"unauthorized":return{close:!1,alert:"forbidden.heading"};default:return{close:!1,alert:"error.generic",code:s}}}function La(s,n){return`${s}.${n?"pending":"cta"}`}function kn(s,n){return!s}function kt(s){return s.trim().length===0}function Ca(s){return s==null?{tooFew:!0}:{tooFew:!1,tod:s.tod===null||s.tod===void 0?"rhythm.tod_none":"rhythm.tod_range",weekdays:s.weekdays.length===0?"rhythm.weekdays_flat":"rhythm.weekdays_top"}}function Ta(s){return s>1}function Da(s,n,e){let t=new Set(n);return s.filter(r=>t.has(r.signature_id)&&r.signature_id!==e).map(r=>({signature_id:r.signature_id,expect:r.expect}))}function Pa(s,n,e){return[...s,...n].filter(t=>!(t.kind===e.kind&&t.id===e.id))}function Aa(s){return s!==null}var za="cancel";function Ma(s){let n=[];return s.reloadRequired&&n.push("reload_required"),s.offline&&n.push("offline"),s.conflict&&n.push("conflict"),s.actionError&&n.push("action_error"),n}function Ye(s){return!s.connected||s.pending}function qa(s){return s?"action_error_banner":"list_error"}function xn(s){switch(s){case"confirm":return"toast.confirmed";case"rename":return"toast.renamed";case"merge":return"toast.merged";case"dismiss":return"toast.dismissed";case"capdel":return"toast.capture_deleted";case"capre":return"toast.capture_reassigned";case"mrgundo":return"toast.mrg_undone";case"bkf":return"toast.bkf_written";case"bkfrm":return"toast.bkf_removed";case"trcancel":return"training.toast.cancelled";case"rbk":return"dev.toast.rolled_back"}}var Ba="cancel";function ql(s,n,e){if(e.length===0)return null;if(e.includes(n))return n;let t=s.indexOf(n);if(t<0)return e[0];let r=Math.min(t,e.length-1);return e[t]??e[r]??null}function Va(s,n){let e=ql(n.previousIds,n.removedId,n.currentIds);return s==="rename"&&e===n.removedId?{select:e,backToList:!1,focus:"rename"}:n.wide?{select:e,backToList:!1,focus:e===null?"heading":"row"}:{select:e,backToList:!0,focus:e===null?"heading":"row"}}function Ha(s,n){let e=s.indexOf(n);if(e<0||s.length<=1)return{kind:"heading"};let t=s[e+1]??s[e-1];return t===void 0?{kind:"heading"}:{kind:"item",key:t}}function Ka(s){return s?"toast.occ_dismissed_low":"toast.occ_dismissed"}function xt(s,n){return(s??null)!==(n??null)}function Na(s){switch(s.state){case"here":return"occ.from_here";case"other":return"occ.from_other";case"gone":return"occ.from_gone";default:return"occ.from_gone"}}function Ua(s,n,e){let t=s.indexOf(n),r=t>=0?s[t+1]:void 0;return r!==void 0&&r!==n?{kind:"item",key:r}:e?{kind:"disclosure"}:{kind:"heading"}}var K={left:44,right:12,top:12,bottom:28},$n=96;function Wa(s,n){let e=Math.max(1,n-K.left-K.right);if(s==="tile")return{w:Math.max(1,n),h:$n};let t=n>=540?200-K.top-K.bottom:176-K.top-K.bottom;return{w:e,h:t}}function se(s){if(!(s>0))return 1;let n=Math.pow(10,Math.floor(Math.log10(s)));for(let e of[1,2,2.5,5,10])if(s<=e*n)return e*n;return 10*n}function ge(s,n,e=0){let t=[];for(let r=0;r<=n;r+=1)t.push(e+(s-e)*r/n);return t}function Ga(s,n){let e=se(n);return{lo:s<0?-se(-s):0,hi:e}}var Bl={s:[5,10,15,30,60,120,300,600],min:[60,120,300,600,900,1800],h:[1800,3600,5400,7200,10800,21600,43200,86400,172800]};function $t(s,n){let e=Math.max(1,s),t=e<6e5?"s":e<108e5?"min":"h",r=n>=540?7:5,a=Bl[t],l=a[a.length-1];for(let u of a)if(Math.floor(e/(u*1e3))+1<=r){l=u;break}let c=[];for(let u=0;u<=e;u+=l*1e3)c.push(u);return{unit:t,ticks:c}}var Vl={s:1e3,min:6e4,h:36e5};function St(s,n,e){let t=s/Vl[n];return E(e,t,Number.isInteger(t)?0:1)??""}function Je(s){let n=s.step_ms,e=[];if(s.k<=1){for(let r=0;r<s.w.length;r+=1)e.push({t:r*n,w:s.w[r]});return e}let t=s.k*n;for(let r=0;r*2<s.w.length;r+=1)e.push({t:(r+.25)*t,w:s.w[2*r]}),e.push({t:(r+.75)*t,w:s.w[2*r+1]});return e}function Se(s){return(Math.round(s*100)/100).toString()}function me(s){let n="",e=!1;for(let t of s){if(t===null){e=!1;continue}n+=`${e?"L":"M"}${Se(t.x)} ${Se(t.y)} `,e=!0}return n.trim()}function Et(s,n,e){let t=[];if(n<=0||e<=0)return t;let r=c=>c/n*e,a=null,l=!1;for(let c of s){if(c.w===null){l=!0;continue}if(l&&a!==null){let u=r(a),p=r(c.t)-u;p>4&&t.push({x:u,w:p})}l=!1,a=c.t}return t}function ja(s,n){return Math.max(0,Math.min(8,s-n))}function Za(s,n){return s.slice(n,n+8)}function Sn(s,n){let e=new Set(n);return s.filter(t=>e.has(t))}function En(s,n){return s.k<=1?n*s.step_ms:(Math.floor(n/2)+(n%2===1?.75:.25))*s.k*s.step_ms}function Ya(s,n){return s.k<=1?n*s.step_ms:(n+.5)*s.k*s.step_ms}function Ja(s,n,e,t){let r=Math.min(s.length,n.length),a="",l=[],c=[],u=()=>{if(l.length>=2){let p=[...c].reverse();a+=`M${l.join(" L ")} L${p.join(" L ")} Z `}l=[],c=[]};for(let p=0;p<r;p+=1){let f=s[p],_=n[p];if(f===null||_===null){u();continue}l.push(`${Se(e(p))} ${Se(t(_))}`),c.push(`${Se(e(p))} ${Se(t(f))}`)}return u(),a.trim()}function Rn(s){if(s===null)return null;let n=null;for(let e of s)e!==null&&(n=n===null?e:Math.max(n,e));return n}function Ln(s){let n=0;for(let e=0;e<s.median.length;e+=1)s.median[e]!==null&&(n=e);return En(s,n)}var he={left:44,right:12,top:24,bottom:28},Oa={wide:160,narrow:144};function Xa(s){let n=Math.max(1,s-he.left-he.right),e=s>=540?Oa.wide:Oa.narrow;return{w:n,h:Math.max(1,e-he.top-he.bottom)}}function Rt(s){let n=s.step_ms,e=[];if(s.k<=1){for(let r=0;r<s.w.length;r+=1)e.push({t:s.start_ms+r*n,w:s.w[r]});return e}let t=s.k*n;for(let r=0;r*2<s.w.length;r+=1)e.push({t:s.start_ms+(r+.25)*t,w:s.w[2*r]}),e.push({t:s.start_ms+(r+.75)*t,w:s.w[2*r+1]});return e}function Lt(s,n,e,t){let r=e-n;return r<=0?0:(s-n)/r*t}var X={left:44,right:12,top:12,bottom:40},Ia={wide:240,narrow:200};function Cn(s){let n=Math.max(1,s-X.left-X.right),e=s>=540?Ia.wide:Ia.narrow;return{w:n,h:Math.max(1,e-X.top-X.bottom)}}var Qa=21600;function Xe(s){return s===3600||s===21600}function eo(s,n){return Math.hypot(s,n)<8}function to(s,n,e){let r=(n??-1/0)+216e5;return Math.min(Math.max(s+108e5,r),e)}function Tn(s,n){return n!==null&&s>n}function no(s,n){return s<n}function Hl(s,n){let e=n>=484;switch(s){case 3600:return e?10:20;case 21600:return e?60:120;case 86400:return e?180:360;case 604800:return e?1440:2880;default:return e?60:120}}var Fa={clock:34,day:58};function Kl(s,n,e,t){if(s.length<2||n<=0)return[...s];let r=1/0;for(let a=1;a<s.length;a+=1)r=Math.min(r,e*(s[a]-s[a-1])/n);return r>=t+8?[...s]:s.filter((a,l)=>l%2===0)}function ro(s,n,e,t){let r=Math.max(1,n*1e3),a=Hl(n,e),l=Be(s-r,s,t,a),c=n===604800?Fa.day:Fa.clock;return Kl(l,r,e,c)}function io(s,n,e,t){if(s.length===0)return[];let r=s.map((a,l)=>l===0||Di(a,n));return s.length>=2&&r[0]&&r[1]&&e>0&&t*(s[1]-s[0])/e<66&&(r[0]=!1),r}var v={hass:null,traces:new Map,devices:{rows:null,loading:!1,error:null},capture:{target:null,newName:"",preview:null,previewKey:null,previewLoading:!1,previewError:null,creating:!1,createError:null,saved:null,resnap:!1},residual:{rangeS:Qa,endMs:null,answer:null},draft:null};function so(s,n){return`${s}:${n}`}function Nl(){return{status:"idle",starts:[],runs:new Map,view:"multiples",collapsed:!1,failedKind:null}}function ao(s,n){return v.traces.get(so(s,n))??Nl()}function Q(s,n,e){v.traces.set(so(s,n),e)}var Ul={"information-outline":"M11,9H13V7H11M12,20C7.59,20 4,16.41 4,12C4,7.59 7.59,4 12,4C16.41,4 20,7.59 20,12C20,16.41 16.41,20 12,20M12,2A10,10 0 0,0 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M11,17H13V11H11V17Z","alert-circle-outline":"M11,15H13V17H11V15M11,7H13V13H11V7M12,2C6.47,2 2,6.5 2,12A10,10 0 0,0 12,22A10,10 0 0,0 22,12A10,10 0 0,0 12,2M12,20A8,8 0 0,1 4,12A8,8 0 0,1 12,4A8,8 0 0,1 20,12A8,8 0 0,1 12,20Z",menu:"M3,6H21V8H3V6M3,11H21V13H3V11M3,16H21V18H3V16Z","arrow-left":"M20,11V13H8L13.5,18.5L12.08,19.92L4.16,12L12.08,4.08L13.5,5.5L8,11H20Z",refresh:"M17.65,6.35C16.2,4.9 14.21,4 12,4A8,8 0 0,0 4,12A8,8 0 0,0 12,20C15.73,20 18.84,17.45 19.73,14H17.65C16.83,16.33 14.61,18 12,18A6,6 0 0,1 6,12A6,6 0 0,1 12,6C13.66,6 15.14,6.69 16.22,7.78L13,11H20V4L17.65,6.35Z","chevron-left":"M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z","chevron-right":"M8.59,16.58L13.17,12L8.59,7.41L10,6L16,12L10,18L8.59,16.58Z","chevron-down":"M7.41,8.58L12,13.17L16.59,8.58L18,10L12,16L6,10L7.41,8.58Z","chevron-up":"M7.41,15.41L12,10.83L16.59,15.41L18,14L12,8L6,14L7.41,15.41Z"},Dn=class extends g{static{this.properties={icon:{type:String}}}static{this.styles=h`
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
  `}render(){let n=this.icon?Ul[this.icon]:void 0;return n?o`<svg viewBox="0 0 24 24" aria-hidden="true"><path d=${n}></path></svg>`:d}};customElements.get("pg-icon")||customElements.define("pg-icon",Dn);var Pn=class extends g{static{this.properties={variant:{type:String,reflect:!0},text:{type:String},actionLabel:{type:String}}}static{this.styles=[m,h`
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

      /* With a bare "1 1 auto" a text wider than the rest of the row became its own
         flex line and left the icon alone above it. The max-width caps the text's
         wrap size at the row minus the icon and one gap (20 + 8 px), so a long text
         wraps inside the row beside the icon; a short text and the action button
         wrap exactly as before (the button still drops below when it does not fit). */
      .text {
        flex: 1 1 auto;
        min-width: 0;
        max-width: calc(100% - 28px);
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
    `]}_onAction(){this.dispatchEvent(new CustomEvent("pg-action",{bubbles:!0,composed:!0}))}render(){let n=this.variant==="danger";return o`
      <div class="banner" role=${n?"alert":"status"}>
        <pg-icon
          icon=${n?"alert-circle-outline":"information-outline"}
        ></pg-icon>
        <span class="text">${this.text}</span>
        ${this.actionLabel?o`<button class="action" type="button" @click=${this._onAction}>
              ${this.actionLabel}
            </button>`:d}
      </div>
    `}};customElements.get("pg-banner")||customElements.define("pg-banner",Pn);var An=class extends g{static{this.properties={variant:{type:String},label:{type:String},ariaLabel:{attribute:"aria-label",type:String},icon:{type:String},disabled:{type:Boolean},type:{type:String},focusMode:{type:String,attribute:"focus",reflect:!0},ariaExpandedState:{type:String,attribute:"aria-expanded"},ariaControlsId:{type:String,attribute:"aria-controls"},description:{type:String}}}static{this.styles=[m,h`
      :host {
        display: inline-block;
      }

      .btn {
        box-sizing: border-box;
        /* The visible control fills its host so the host's hit geometry equals
           the button a user sees (UI-SPEC Phase 20 BLOCKER, UI-REVIEW fix #1):
           a consumer that stretches the host (flex: 1 1 auto / width: 100%)
           must not leave a phantom tap zone beside the outlined pill, where a
           tap would still hit the host and act. The host stays inline-block and
           shrink-to-fits this button when it is not stretched. */
        width: 100%;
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
    `]}_onClick(n){this.disabled&&(n.stopImmediatePropagation(),n.preventDefault())}_hasDescription(){return this.description!==void 0&&this.description!==""}render(){let n=this.variant??"text",e="pg-button-description";return o`
      <button
        class="btn ${n}"
        type=${this.type??"button"}
        aria-label=${this.ariaLabel||d}
        aria-disabled=${this.disabled?"true":d}
        aria-expanded=${this.ariaExpandedState||d}
        aria-controls=${this.ariaControlsId||d}
        aria-describedby=${this._hasDescription()?e:d}
        @click=${this._onClick}
      >
        ${this.icon?o`<pg-icon icon=${this.icon}></pg-icon>`:d}
        ${this.label?o`<span class="text">${this.label}</span>`:d}
        <slot></slot>
      </button>
      ${this._hasDescription()?o`<p class="description pg-label" id=${e}>${this.description}</p>`:d}
    `}};customElements.get("pg-button")||customElements.define("pg-button",An);var zn=class extends g{static{this.properties={hass:{attribute:!1},narrow:{type:Boolean},showBack:{type:Boolean},refreshLabel:{type:String},backLabel:{type:String}}}static{this.styles=[m,h`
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
    `]}_onMenu(){this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:!0,composed:!0}))}_onRefresh(){this.dispatchEvent(new CustomEvent("pg-refresh",{bubbles:!0,composed:!0}))}_onBack(){this.dispatchEvent(new CustomEvent("pg-back",{bubbles:!0,composed:!0}))}render(){let n=ct(this.hass?.language),e=Sa(this.narrow,this.hass?.dockedSidebar);return o`
      <header class="toolbar">
        <div class="leading">
          ${this.showBack?o`<pg-button
                variant="icon"
                icon="arrow-left"
                .ariaLabel=${this.backLabel||i(n,"nav.back")}
                @click=${this._onBack}
              ></pg-button>`:e?o`<pg-button
                  variant="icon"
                  icon="menu"
                  .ariaLabel=${i(n,"nav.menu")}
                  @click=${this._onMenu}
                ></pg-button>`:d}
        </div>
        <h1 class="title">${i(n,"app.title")}</h1>
        <div class="trailing">
          <pg-button
            variant="icon"
            icon="refresh"
            .ariaLabel=${this.refreshLabel||i(n,"nav.refresh")}
            @click=${this._onRefresh}
          ></pg-button>
        </div>
      </header>
    `}};customElements.get("pg-toolbar")||customElements.define("pg-toolbar",zn);var Mn=class extends g{constructor(){super(...arguments);this._focusActiveOnUpdate=!1}static{this.properties={lang:{type:String},ids:{attribute:!1},active:{type:String},rtl:{type:Boolean}}}static{this.styles=[m,h`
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
        /* Fallback for a label set that can never fit: whole tabs move to a
           second 48 px row rather than clipping or scrolling (D-36). */
        flex-wrap: wrap;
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
        padding: 0 4px;
        flex: 1 1 auto;
        min-width: 44px;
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

      /* From 648 px every tab renders at its fixed width; the padding is
         restated because the base rule's padding is now the narrow 4 px. Five
         120 px tabs plus the 48 px strip padding need 648 px, so the 600-647 px
         band keeps the flexible phone layout and five tabs never scroll
         sideways (D-38, extends D-36). */
      @container (min-width: 648px) {
        .tab {
          flex: 0 0 auto;
          min-width: 120px;
          padding: 0 16px;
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
    `]}_select(e){this.dispatchEvent(new CustomEvent("pg-tab",{detail:e,bubbles:!0,composed:!0}))}_onKeydown(e,t){let r=$a(t,e.key,this.rtl===!0);r!==t&&(e.preventDefault(),this._focusActiveOnUpdate=!0,this._select(r))}updated(e){this._focusActiveOnUpdate&&e.has("active")&&(this._focusActiveOnUpdate=!1,this._focusActive())}_focusActive(){this.renderRoot.querySelector("button.selected")?.focus()}render(){let e=this.lang??"en",t=this.ids??[];return o`<div class="strip" role="tablist" aria-label=${i(e,"tab.label")}>
      ${t.map(r=>{let a=r===this.active;return o`<button
          id=${`tab-${r}`}
          class="tab ${a?"selected":""}"
          role="tab"
          type="button"
          aria-selected=${a?"true":"false"}
          aria-controls=${`panel-${r}`}
          tabindex=${a?"0":"-1"}
          @click=${()=>this._select(r)}
          @keydown=${l=>this._onKeydown(l,r)}
        >${i(e,`tab.${r}`)}</button>`})}
    </div>`}};customElements.get("pg-tabs")||customElements.define("pg-tabs",Mn);function Ol(s){if(typeof s!="string")return null;let n=s.trim();return n.length>0?n:null}function Qe(s,n=[]){let e=s.resembles??null,t=s.overlaps??null,r=t!==null;if(e===null)return{kind:"none",uuid:null,device:null,showOverlapsChip:r,canMerge:!1};let a=t!==null&&typeof t.uuid=="string"&&t.uuid.length>0?t.uuid:null,l=a!==null&&a===e.uuid,c=s.kind==="switched"&&n.some(u=>u.uuid===e.uuid);return{kind:l?"combined":"resembles",uuid:e.uuid,device:Ol(e.device),showOverlapsChip:l?!1:r,canMerge:c}}function et(s,n){return s.kind==="combined"?s.device===null?i(n,"chip.resembles_overlaps_unknown"):i(n,"chip.resembles_overlaps",{device:s.device}):s.device===null?i(n,"chip.resembles_unknown"):i(n,"chip.resembles",{device:s.device})}function oo(s,n){let e=s.device;return{compare:e===null?i(n,"resembles.compare_unknown"):i(n,"resembles.compare",{device:e}),merge:e===null?i(n,"resembles.merge_unknown"):i(n,"resembles.merge",{device:e})}}function lo(s,n){let e=i(n,"common.na"),t=s.resembles??null,r=t===null?null:t.this,a=t===null?null:t.other;return{thisStep:H(r?.step_w)??e,thisDuration:P(r?.dur_s)??e,otherStep:H(a?.step_w)??e,otherDuration:P(a?.dur_s)??e}}var qn=class extends g{static{this.properties={label:{type:String},preview:{type:Boolean},emphasis:{type:Boolean}}}static{this.styles=[m,h`
      :host {
        display: inline-flex;
        min-width: 0;
        max-width: 100%;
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
        overflow-wrap: anywhere;
        text-align: start;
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
    `]}render(){let n=this.preview&&!this.emphasis?"preview":"",e=this.emphasis?"emphasis":"";return o`
      <span class="chip pg-term ${n} ${e}">${this.label}</span>
    `}};customElements.get("pg-chip")||customElements.define("pg-chip",qn);var Bn=class extends g{static{this.properties={lang:{type:String},row:{attribute:!1},selected:{type:Boolean}}}static{this.styles=[m,h`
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
    `]}_meta(n){let e=i(n,"common.na"),t=this.row.runs===null?e:L(n,"row.runs",this.row.runs),r;return this.row.status==="capture_preview"?r=this.row.examples===null?e:L(n,"row.examples",this.row.examples):r=this.row.share_train===null?e:i(n,"row.share",{pct:pe(n,this.row.share_train)??e}),`${r} · ${t}`}_chips(n){let e=this.row,t=[];(e.status==="preview"||e.status==="capture_preview")&&t.push(o`<pg-chip preview .label=${i(n,"chip.preview")}></pg-chip>`),e.status==="capture_preview"&&t.push(o`<pg-chip .label=${i(n,"chip.capture")}></pg-chip>`);let r=Qe(e);if(r.kind!=="none"&&t.push(o`<pg-chip .label=${et(r,n)}></pg-chip>`),r.showOverlapsChip&&e.overlaps!==null){let a=e.overlaps.device?i(n,"chip.overlaps",{device:e.overlaps.device}):i(n,"chip.overlaps_unknown");t.push(o`<pg-chip .label=${a}></pg-chip>`)}return e.similar_dismissed&&t.push(o`<pg-chip .label=${i(n,"chip.similar_dismissed")}></pg-chip>`),e.aliases_count>0&&t.push(o`<pg-chip .label=${i(n,"chip.merged",{n:e.aliases_count})}></pg-chip>`),e.plug_session_active&&t.push(o`<pg-chip .label=${i(n,"chip.plug_session")}></pg-chip>`),e.merge_outcome!=null&&t.push(o`<pg-chip .label=${i(n,"chip.merge_returned")}></pg-chip>`),t}_onClick(){this.dispatchEvent(new CustomEvent("pg-select",{detail:this.row.signature_id,bubbles:!0,composed:!0}))}render(){if(!this.row)return d;let n=this.lang??"en",e=this._chips(n);return o`
      <button
        class="row ${this.selected?"selected":""}"
        type="button"
        aria-current=${this.selected?"true":d}
        @click=${this._onClick}
      >
        <span class="name pg-heading"
          >${this.row.name??i(n,"candidate.unnamed")}</span
        >
        <span class="meta pg-label">${this._meta(n)}</span>
        ${e.length?o`<span class="chips">${e}</span>`:d}
      </button>
    `}};customElements.get("pg-candidate-row")||customElements.define("pg-candidate-row",Bn);var Vn=class extends g{static{this.properties={lang:{type:String},rows:{attribute:!1},total:{type:Number},truncated:{type:Boolean},selected:{type:String},mergeHidden:{type:Number}}}static{this.styles=[m,h`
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
    `]}focusRow(n){let t=Array.from(this.renderRoot.querySelectorAll("pg-candidate-row")).find(a=>a.row?.signature_id===n);if(!t)return;(t.shadowRoot?.querySelector("button")??t).focus()}focusHeading(){this.renderRoot.querySelector(".heading")?.focus()}_onSelect(n){n.stopPropagation(),this.dispatchEvent(new CustomEvent("pg-select",{detail:n.detail,bubbles:!0,composed:!0}))}render(){let n=this.lang??"en",e=this.rows??[];return o`
      <h2 class="heading pg-heading" tabindex="-1">
        ${i(n,"list.heading_count",{n:this.total??e.length})}
      </h2>
      <p class="note pg-label">${i(n,"list.note")}</p>
      <ul class="rows" @pg-select=${this._onSelect}>
        ${e.map(t=>o`<li>
            <pg-candidate-row
              .lang=${n}
              .row=${t}
              .selected=${t.signature_id===this.selected}
            ></pg-candidate-row>
          </li>`)}
      </ul>
      ${this.mergeHidden>=1?o`<p class="hidden-note pg-label">
            ${L(n,"mrg.review_note",this.mergeHidden)}
          </p>`:d}
      ${this.truncated?o`<p class="truncated pg-label">
            ${i(n,"list.truncated",{shown:e.length,total:this.total})}
          </p>`:d}
    `}};customElements.get("pg-candidate-list")||customElements.define("pg-candidate-list",Vn);var Hn=class extends g{static{this.properties={label:{type:String}}}static{this.styles=[m,h`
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

      /* The text span takes the notice's free width so slotted block content
         (the S61 figures table) can use it; single-line notices look the same. */
      .notice > span {
        flex: 1 1 auto;
        min-width: 0;
      }

      pg-icon {
        flex: 0 0 auto;
        width: 20px;
        height: 20px;
      }
    `]}render(){return o`<div class="notice" role="note">
      <pg-icon icon="information-outline"></pg-icon>
      <span class="pg-body">${this.label}<slot></slot></span>
    </div>`}};customElements.get("pg-notice")||customElements.define("pg-notice",Hn);function co(s,n,e){return s==null||!Array.isArray(s.counts)||s.tz!==e?"unavailable":n>0?"table":"none"}function uo(s,n){let e=Math.max(0,Math.floor(s)),t=Math.max(0,Math.floor(n));return e===0||t===0?0:e*3<=t?1:e*3<=t*2?2:3}function po(s){let n=Math.max(0,Math.floor(s)),e=Math.floor(n/3),t=Math.floor(2*n/3),r=[{level:1,from:1,to:e},{level:2,from:e+1,to:t},{level:3,from:t+1,to:n}],a=[{level:0,from:0,to:0}];for(let l of r)l.from<=l.to&&a.push(l);return a}var Il=640;function ho(s){return s>=Il?"weekdays":"hours"}function go(s){let n=0;for(let e of s?.counts??[])for(let t of e)t>n&&(n=t);return n}function mo(s){let n=t=>String(t).padStart(2,"0"),e=(Math.floor(s)%24+24)%24;return[`${n(e)}:00`,`${n((e+1)%24)}:00`]}var Kn=[0,1,2,3,4,5,6],Nn=Array.from({length:24},(s,n)=>n),Un=class extends g{constructor(){super(...arguments);this._cw=0;this._observer=null}static{this.properties={lang:{type:String},heat:{attribute:!1},_cw:{state:!0}}}static{this.styles=[m,h`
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
    `]}firstUpdated(){this._observe()}updated(e){e.has("heat")&&this._measure()}disconnectedCallback(){super.disconnectedCallback(),this._observer?.disconnect(),this._observer=null}_observe(){if(typeof ResizeObserver>"u"){this._measure();return}this._observer=new ResizeObserver(e=>{let t=e[0]?.contentRect?.width??this.clientWidth;t!==this._cw&&(this._cw=t)}),this._observer.observe(this),this._measure()}_measure(){let e=this.clientWidth;e>0&&e!==this._cw&&(this._cw=e)}_cell(e,t,r,a,l){let c=uo(a,l),[u,p]=mo(r),f=ie(e,[t]),y=i(e,a===1?"heat.cell.one":"heat.cell.other",{day:f,from:u,to:p,n:a});return o`<td
      class="l${c}"
      title=${y}
      aria-label=${y}
    >
      ${a>0?a:d}
    </td>`}_weekdaysTable(e,t,r){return o`
      <table class="by-weekday" aria-label=${i(e,"heat.table_label")}>
        <thead>
          <tr>
            <th class="pg-term corner-head" scope="col">
              <span class="visually-hidden">${i(e,"heat.corner")}</span>
            </th>
            ${Nn.map(a=>o`<th class="pg-term" scope="col">
                ${String(a).padStart(2,"0")}
              </th>`)}
          </tr>
        </thead>
        <tbody>
          ${Kn.map(a=>o`
              <tr>
                <th class="pg-term rowhead" scope="row">
                  ${ie(e,[a])}
                </th>
                ${Nn.map(l=>this._cell(e,a,l,t.counts[a]?.[l]??0,r))}
              </tr>
            `)}
        </tbody>
      </table>
    `}_hoursTable(e,t,r){return o`
      <table class="by-hour" aria-label=${i(e,"heat.table_label")}>
        <thead>
          <tr>
            <th class="pg-term corner-head" scope="col">
              <span class="visually-hidden">${i(e,"heat.corner")}</span>
            </th>
            ${Kn.map(a=>o`<th class="pg-term" scope="col">
                ${ie(e,[a])}
              </th>`)}
          </tr>
        </thead>
        <tbody>
          ${Nn.map(a=>o`
              <tr>
                <th class="pg-term rowhead" scope="row">
                  ${String(a).padStart(2,"0")}
                </th>
                ${Kn.map(l=>this._cell(e,l,a,t.counts[l]?.[a]??0,r))}
              </tr>
            `)}
        </tbody>
      </table>
    `}_rangeText(e){return e.from===e.to?`${e.from}`:`${e.from}–${e.to}`}_legend(e,t){return o`
      <div class="legend pg-label">
        <span>${i(e,"heat.legend")}</span>
        ${po(t).map(r=>o`<span class="entry">
            <span class="swatch l${r.level}" aria-hidden="true"></span>
            <span>${this._rangeText(r)}</span>
          </span>`)}
      </div>
    `}render(){let e=this.lang??"en",t=this.heat;if(!t||!Array.isArray(t.counts))return d;let r=go(t),a=ho(this._cw)==="weekdays"?this._weekdaysTable(e,t,r):this._hoursTable(e,t,r);return o`${a}${this._legend(e,r)}`}};customElements.get("pg-heatmap")||customElements.define("pg-heatmap",Un);var fo=5,Fl=0,Wl="⁨",Gl="⁩",On=class extends g{constructor(){super(...arguments);this._expanded=!1;this._showAll=!1;this._regionId=`pg-dismissed-${Fl+=1}`}static{this.properties={lang:{type:String},tz:{type:String},dismissed:{attribute:!1},targetKey:{type:String},pendingId:{type:String},offline:{type:Boolean},_expanded:{state:!0},_showAll:{state:!0}}}static{this.styles=[m,h`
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
    `]}_onToggle(){this._expanded=!this._expanded}_onShowAll(){this._showAll=!this._showAll}_restore(e){this.offline||this.dispatchEvent(new CustomEvent("pg-occurrence-restore",{detail:{id:e},bubbles:!0,composed:!0}))}focusRestore(e){let r=[...this.renderRoot.querySelectorAll("pg-button[data-id]")].find(l=>l.getAttribute("data-id")===e)??null;if(!this._expanded){this.focusDisclosure();return}if(r===null){this.focusDisclosure();return}(r.shadowRoot?.querySelector("button")??r).focus()}focusDisclosure(){let e=this.renderRoot.querySelector("pg-button.disclosure");(e?.shadowRoot?.querySelector("button")??e)?.focus()}willUpdate(e){if(e.has("targetKey")){let t=e.get("targetKey");xt(t,this.targetKey)&&(this._expanded=!1,this._showAll=!1)}}_provenance(e,t){let r=i(e,"common.na"),a=t.owner?.name??r,l=t.owner?Na(t.owner):"occ.from_gone";return i(e,l,{name:`${Wl}${a}${Gl}`})}_row(e,t){let r=i(e,"common.na"),a=x(t.start_ms,this.tz,e)??r,l=t.id===this.pendingId;return o`
      <li class="row">
        <div class="text">
          <span class="when pg-body">${a}</span>
          <span class="meta pg-label">
            <span>${P(t.dur_s)??r}</span>
            <span>·</span>
            <span>${H(t.step_w)??r}</span>
            <span>·</span>
            <span>${U(e,t.energy_wh)??r}</span>
            ${t.captured?o`<pg-chip
                  .label=${i(e,"runs.source.captured")}
                ></pg-chip>`:d}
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
          .ariaLabel=${i(e,"occ.restore_aria",{when:a})}
          @click=${()=>this._restore(t.id)}
        ></pg-button>
      </li>
    `}render(){let e=this.dismissed??[];if(e.length===0)return d;let t=this.lang??"en",r=e.length,a=this._showAll?e:e.slice(0,fo);return o`
      <div class="stack">
        <pg-button
          class="disclosure"
          variant="text"
          data-disclosure
          .icon=${this._expanded?"chevron-up":"chevron-down"}
          .label=${i(t,"occ.section",{n:r})}
          aria-expanded=${this._expanded?"true":"false"}
          aria-controls=${this._regionId}
          @click=${this._onToggle}
        ></pg-button>
        <div class="panel" id=${this._regionId} ?hidden=${!this._expanded}>
          <p class="note pg-label">${i(t,"occ.global_note")}</p>
          <ul class="list" aria-label=${i(t,"occ.list_label",{n:r})}>
            ${a.map(l=>this._row(t,l))}
          </ul>
          ${e.length>fo?o`<pg-button
                class="toggle"
                variant="text"
                .label=${this._showAll?i(t,"runs.show_less"):i(t,"runs.show_all",{n:r})}
                @click=${this._onShowAll}
              ></pg-button>`:d}
        </div>
      </div>
    `}};customElements.get("pg-dismissed-list")||customElements.define("pg-dismissed-list",On);var vo=5,In=class extends g{constructor(){super(...arguments);this._expanded=!1}static{this.properties={lang:{type:String},tz:{type:String},occurrences:{attribute:!1},nTotal:{type:Number},targetKey:{type:String},dismissedCount:{type:Number},dismissed:{attribute:!1},pendingRestoreId:{type:String},belowMin:{attribute:!1},pendingStart:{type:Number},offline:{type:Boolean},_expanded:{state:!0}}}static{this.styles=[m,h`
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
    >`}_onToggle(){this._expanded=!this._expanded}_dismiss(e){this.offline||e.start_ms===null||e.start_ms===void 0||this.dispatchEvent(new CustomEvent("pg-occurrence-dismiss",{detail:{start_ms:e.start_ms,plug_labelled:e.plug_labelled===!0,when_ms:e.start_ms,origin:"row"},bubbles:!0,composed:!0}))}focusRun(e){let t=this.renderRoot.querySelector(`pg-button[data-start="${e}"]`);(t?.shadowRoot?.querySelector("button")??t)?.focus()}focusHeading(){this.renderRoot.querySelector("h4.heading")?.focus()}focusRestore(e){this.renderRoot.querySelector("pg-dismissed-list")?.focusRestore(e)}focusDisclosure(){this.renderRoot.querySelector("pg-dismissed-list")?.focusDisclosure()}willUpdate(e){if(e.has("targetKey")){let t=e.get("targetKey");xt(t,this.targetKey)&&(this._expanded=!1)}}render(){let e=this.lang??"en",t=this.occurrences??[],r=this._expanded?t:t.slice(0,vo),a=this.nTotal??t.length,l=i(e,"common.na"),u=(this.dismissedCount??0)>0?"runs.all_dismissed":"runs.none";return o`
      <h4 class="heading pg-heading" tabindex="-1">
        ${i(e,"runs.heading")}
      </h4>
      ${t.length===0?o`<p class="none pg-body">${i(e,u)}</p>`:o`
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
              ${r.map(p=>{let f=p.start_ms??null,_=f!==null&&f===this.pendingStart,y=x(f,this.tz,e)??l;return o`
                  <div class="rrow pg-body" role="row">
                    <span class="cell when" role="cell">${y}</span>
                    <span class="cell dur" role="cell"
                      >${P(p.dur_s)??l}</span
                    >
                    <span class="cell step" role="cell"
                      >${H(p.step_w)??l}</span
                    >
                    <span class="cell energy" role="cell"
                      >${U(e,p.energy_wh)??l}</span
                    >
                    <span class="cell source" role="cell"
                      >${this._source(e,p)}</span
                    >
                    <span class="cell action" role="cell">
                      <pg-button
                        variant="text"
                        focus="inset"
                        data-start=${f??d}
                        .label=${_?i(e,"occ.dismiss_pending"):i(e,"occ.dismiss")}
                        .ariaLabel=${i(e,"occ.dismiss_aria",{when:y})}
                        .disabled=${this.offline||_||f===null}
                        @click=${()=>this._dismiss(p)}
                      ></pg-button>
                    </span>
                  </div>
                `})}
            </div>
            ${t.length>vo?o`<pg-button
                  class="toggle"
                  variant="text"
                  .label=${this._expanded?i(e,"runs.show_less"):i(e,"runs.show_all",{n:t.length})}
                  @click=${this._onToggle}
                ></pg-button>`:d}
            ${a>t.length?o`<p class="more pg-label">
                  ${i(e,"runs.more",{n:a-t.length})}
                </p>`:d}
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
            .label=${L(e,"occ.below_min",this.belowMin.n,{min:this.belowMin.min})}
          ></pg-notice>`:d}
    `}};customElements.get("pg-runs-table")||customElements.define("pg-runs-table",In);var Fn=class extends g{static{this.properties={lang:{type:String},tz:{type:String},evidence:{attribute:!1},checking:{type:Boolean},targetKey:{type:String},pendingStart:{type:Number},pendingRestoreId:{type:String},offline:{type:Boolean}}}static{this.styles=[m,h`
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
    `]}get _data(){let n=this.evidence;return n&&n.state==="ready"&&n.data?n.data:null}_onCheck(){this.checking||this.dispatchEvent(new CustomEvent("pg-check",{bubbles:!0,composed:!0}))}_runsTable(){return this.renderRoot.querySelector("pg-runs-table")}focusRun(n){this._runsTable()?.focusRun(n)}focusHeading(){this._runsTable()?.focusHeading()}focusRestore(n){this._runsTable()?.focusRestore(n)}focusDisclosure(){this._runsTable()?.focusDisclosure()}_overview(n,e){let t=i(n,"common.na"),r=e?.n_captured??0,a=e?.window?.observed_days,l=e?.window?.n_days;return o`
      <dl class="grid">
        <div>
          <dt class="pg-term">${i(n,"ov.runs")}</dt>
          <dd class="pg-body">${e?.n_runs??t}</dd>
        </div>
        ${r>0?o`<div>
              <dt class="pg-term">${i(n,"ov.captured")}</dt>
              <dd class="pg-body">${r}</dd>
            </div>`:d}
        <div>
          <dt class="pg-term">${i(n,"ov.first")}</dt>
          <dd class="pg-body">
            ${x(e?.first_ms,this.tz,n)??t}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${i(n,"ov.last")}</dt>
          <dd class="pg-body">${x(e?.last_ms,this.tz,n)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(n,"ov.observed")}</dt>
          <dd class="pg-body">
            ${a===void 0||l===void 0?t:i(n,"ov.observed_value",{observed:a,days:l})}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${i(n,"ov.tz")}</dt>
          <dd class="pg-body">${e?this.tz:t}</dd>
        </div>
      </dl>
    `}_rhythm(n,e){let t=i(n,"common.na"),r=Ca(e.rhythm??null);if(r.tooFew)return o`<p class="pg-body">
        ${i(n,"rhythm.too_few",{n:e.n_runs??0,min:e.rhythm_min_runs??0})}
      </p>`;let a=e.rhythm,l=r.tod==="rhythm.tod_range"&&a?.tod?i(n,"rhythm.tod_range",{from:ye(a.tod.from_min)??t,to:ye(a.tod.to_min)??t}):i(n,r.tod),c=r.weekdays==="rhythm.weekdays_top"?i(n,"rhythm.weekdays_top",{days:ie(n,a?.weekdays??[])}):i(n,r.weekdays),u=i(n,"rhythm.basis",{n:e.n_runs??0,d:e.window?.observed_days??0});return o`
      <dl class="grid">
        <div>
          <dt class="pg-term">${i(n,"rhythm.freq")}</dt>
          <dd class="pg-body">
            ${i(n,"rhythm.freq_value",{perDay:E(n,a?.runs_per_day,1)??t,perWeek:E(n,a?.runs_per_week,1)??t})}
          </dd>
        </div>
        <div>
          <dt class="pg-term">${i(n,"rhythm.tod")}</dt>
          <dd class="pg-body">${l}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(n,"rhythm.weekdays")}</dt>
          <dd class="pg-body">${c}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(n,"rhythm.gap")}</dt>
          <dd class="pg-body">${Fe(a?.gap_median_s)??t}</dd>
        </div>
      </dl>
      <p class="basis pg-label">${u}</p>
    `}_heat(n,e){let t=e.n_runs??0,r=e.heat??null,a=co(r,t,this.tz);return a==="unavailable"?o`<p class="heat-unavailable pg-body">
        ${i(n,"heat.unavailable")}
      </p>`:a==="none"?o`<p class="heat-none pg-body">${i(n,"heat.none")}</p>`:o`
      <p class="heat-caption pg-label">
        ${L(n,"heat.caption",t,{tz:this.tz})}
      </p>
      <pg-heatmap .lang=${n} .heat=${r}></pg-heatmap>
    `}_profile(n,e){let t=i(n,"common.na"),r=e.profile,a=r?.phase,l=a?`L${String(a).slice(-1).toUpperCase()}`:t;return o`
      <dl class="grid">
        <div>
          <dt class="pg-term">${i(n,"profile.step")}</dt>
          <dd class="pg-body">${H(r?.step_w?.p50)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(n,"profile.duration")}</dt>
          <dd class="pg-body">${P(r?.dur_s?.p50)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(n,"profile.per_run")}</dt>
          <dd class="pg-body">${U(n,r?.wh_per_run)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(n,"profile.per_day")}</dt>
          <dd class="pg-body">${U(n,r?.wh_per_day)??t}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(n,"profile.phase")}</dt>
          <dd class="pg-body">${l}</dd>
        </div>
      </dl>
    `}_hintLabel(n,e,t,r){switch(e){case"few_runs":return i(n,"hint.few_runs",{n:t});case"wide_step_spread":return i(n,"hint.wide_step_spread");case"short_coverage":return i(n,"hint.short_coverage",{d:r});default:return i(n,"hint.unknown",{code:e})}}_hints(n,e){let t=e.hints??[];if(t.length===0)return o`<p class="pg-body">${i(n,"hints.none")}</p>`;let r=e.n_runs??0,a=e.window?.observed_days??0;return o`
      <div class="hints">
        ${t.map(l=>o`<pg-chip
            .label=${this._hintLabel(n,l,r,a)}
          ></pg-chip>`)}
      </div>
    `}render(){let n=this.lang??"en",e=this.evidence?.state??"none",t=this._data,r;return e==="pending"?r=o`
        <p class="message pg-body">${i(n,"evidence.pending")}</p>
        <pg-button
          class="check"
          variant="text"
          .label=${i(n,"evidence.pending_action")}
          .disabled=${this.checking||this.offline}
          @click=${this._onCheck}
        ></pg-button>
      `:e==="failed"?r=o`<p class="message pg-body">${i(n,"evidence.failed")}</p>`:e==="ready"&&t?r=o`
        <div class="sections">
          <section>${this._overview(n,t)}</section>
          <section>
            <pg-runs-table
              .lang=${n}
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
                ${i(n,"evidence.recomputing")}
                <pg-button
                  variant="text"
                  focus="inset"
                  .label=${i(n,"evidence.pending_action")}
                  .disabled=${this.checking||this.offline}
                  @click=${this._onCheck}
                ></pg-button>
              </p>`:d}
          <section>
            <h4 class="pg-heading">${i(n,"rhythm.heading")}</h4>
            ${this._rhythm(n,t)}
          </section>
          <section>
            <h4 class="pg-heading">${i(n,"heat.heading")}</h4>
            ${this._heat(n,t)}
          </section>
          <section>
            <h4 class="pg-heading">${i(n,"profile.heading")}</h4>
            ${this._profile(n,t)}
          </section>
          <section>
            <h4 class="pg-heading">${i(n,"hints.heading")}</h4>
            ${this._hints(n,t)}
          </section>
        </div>
      `:r=this._overview(n,null),o`
      <div class="head">
        <h3 class="heading pg-heading">${i(n,"evidence.heading")}</h3>
        <span class="caveat pg-label">${i(n,"evidence.caveat")}</span>
      </div>
      ${r}
    `}};customElements.get("pg-evidence")||customElements.define("pg-evidence",Fn);var Wn=class extends g{static{this.properties={options:{attribute:!1},value:{type:String},ariaLabel:{attribute:"aria-label",type:String},disabled:{type:Boolean},full:{type:Boolean,reflect:!0}}}static{this.styles=[m,h`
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
    `]}_onSelect(n){this.disabled||n===this.value||this.dispatchEvent(new CustomEvent("pg-change",{detail:n,bubbles:!0,composed:!0}))}render(){return o`<div
      class="group"
      role="group"
      aria-label=${this.ariaLabel||d}
    >
      ${(this.options??[]).map(n=>o`<button
          type="button"
          aria-pressed=${n.value===this.value?"true":"false"}
          aria-disabled=${this.disabled?"true":d}
          @click=${()=>this._onSelect(n.value)}
        >
          ${n.label}
        </button>`)}
    </div>`}};customElements.get("pg-segmented")||customElements.define("pg-segmented",Wn);var jl=0,Gn=class extends g{constructor(){super(...arguments);this._w=0;this._ro=null;this._uid=`pg-gap-${jl+=1}`}static{this.properties={mode:{type:String},trace:{attribute:!1},traces:{attribute:!1},spanMs:{type:Number},maxW:{type:Number},fallMs:{attribute:!1},ariaLabel:{type:String},lang:{type:String},height:{type:Number},fromMs:{attribute:!1},toMs:{attribute:!1},ticks:{attribute:!1},riseMs:{attribute:!1},fallMsAbs:{attribute:!1},windowFromMs:{attribute:!1},windowToMs:{attribute:!1},tz:{type:String}}}static{this.styles=[m,h`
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
    `]}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure()))}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null}firstUpdated(){this._observe(),this._measure()}updated(){this._observe(),this._measure()}_observe(){let e=this.renderRoot.querySelector("figure");e&&this._ro&&this._ro.observe(e)}_measure(){let e=this.renderRoot.querySelector("figure"),t=e?Math.round(e.getBoundingClientRect().width):0;t!==this._w&&(this._w=t,this.requestUpdate())}_seriesPath(e,t,r){let a=Je(e).map(l=>l.w===null?null:{x:t(l.t),y:r(l.w)});return me(a)}_tile(){let e=Math.max(1,this._w),t=this.height??$n,r=this.spanMs>0?this.spanMs:1,a=this.maxW>0?this.maxW:1,l=1,c=t-1,u=y=>y/r*e,p=y=>c-Math.min(1,Math.max(0,y/a))*(c-l),f=this.trace?this._seriesPath(this.trace,u,p):"",_=this.fallMs===null||this.fallMs===void 0?null:u(this.fallMs);return o`
      <figure>
        <svg
          width=${e}
          height=${t}
          viewBox="0 0 ${e} ${t}"
          role="img"
          aria-label=${this.ariaLabel||d}
        >
          ${S`<line class="topline" x1="0" y1=${l} x2=${e} y2=${l} vector-effect="non-scaling-stroke"></line>`}
          ${S`<line class="baseline axis" x1="0" y1=${c} x2=${e} y2=${c} vector-effect="non-scaling-stroke"></line>`}
          ${f?S`<path class="series" d=${f} vector-effect="non-scaling-stroke"></path>`:d}
          ${_!==null?S`<line class="fall" x1=${_} y1=${c} x2=${_} y2=${c-8} vector-effect="non-scaling-stroke"></line>`:d}
        </svg>
      </figure>
    `}_overlay(){let e=this.lang??"en",t=Math.max(1,this._w),r=Wa("overlay",t),a=t>=540?200:176,l=K.left,c=K.top,u=this.spanMs>0?this.spanMs:1,p=this.maxW>0?this.maxW:1,f=t>=540?4:3,_=b=>l+b/u*r.w,y=b=>c+r.h-Math.min(1,Math.max(0,b/p))*r.h,k=ge(p,f),R=$t(u,r.w),T=(this.traces??[]).filter(b=>b.trace!==null),B=!1,C=[];for(let b of T)if(b.trace){b.trace.gaps>0&&(B=!0);for(let D of Et(Je(b.trace),u,r.w))C.push({x:l+D.x,w:D.w})}return o`
      <figure>
        <svg
          width=${t}
          height=${a}
          viewBox="0 0 ${t} ${a}"
          role="img"
          aria-label=${this.ariaLabel||d}
        >
          <defs>
            <pattern id=${this._uid} width="4" height="4" patternUnits="userSpaceOnUse">
              <circle cx="1" cy="1" r="0.5" fill="var(--pg-chart-hatch)"></circle>
            </pattern>
          </defs>
          ${k.map(b=>S`<line
              class="gridline"
              x1=${l}
              y1=${y(b)}
              x2=${l+r.w}
              y2=${y(b)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${C.map(b=>S`<rect
              x=${b.x}
              y=${c}
              width=${b.w}
              height=${r.h}
              fill=${`url(#${this._uid})`}
            ></rect>`)}
          ${T.map(b=>b.trace?S`<path
                  class="series"
                  d=${this._seriesPath(b.trace,_,y)}
                  vector-effect="non-scaling-stroke"
                ></path>`:d)}
          ${S`<line class="axis" x1=${l} y1=${c} x2=${l} y2=${c+r.h} vector-effect="non-scaling-stroke"></line>`}
          ${S`<line class="axis" x1=${l} y1=${c+r.h} x2=${l+r.w} y2=${c+r.h} vector-effect="non-scaling-stroke"></line>`}
          ${S`<text x=${l-8} y=${c-2} text-anchor="end">${i(e,"chart.unit")}</text>`}
          ${k.map(b=>S`<text x=${l-8} y=${y(b)+4} text-anchor="end"
              >${Math.round(b)}</text
            >`)}
          ${R.ticks.map(b=>S`<g>
              <line
                class="tick"
                x1=${_(b)}
                y1=${c+r.h}
                x2=${_(b)}
                y2=${c+r.h+4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${_(b)} y=${c+r.h+16} text-anchor="middle"
                >${St(b,R.unit,e)}</text
              >
            </g>`)}
        </svg>
        <p class="axis-caption pg-label">${i(e,"traces.axis_x")}</p>
        <p class="legend pg-label">
          ${L(e,"row.runs",T.length)}${B?o` · ${i(e,"chart.gap_legend")}`:d}
        </p>
      </figure>
    `}_absolute(){let e=this.lang??"en",t=this.tz??"UTC",r=Math.max(1,this._w),a=Xa(r),l=r>=540?160:144,c=he.left,u=he.top,p=this.fromMs??0,f=this.toMs??0,_=this.maxW>0?this.maxW:1,y=2,k=M=>c+Lt(M,p,f,a.w),R=M=>u+a.h-Math.min(1,Math.max(0,M/_))*a.h,T=ge(_,y),B=this.trace?Rt(this.trace).map(M=>M.w===null?null:{x:k(M.t),y:R(M.w)}):[],C=me(B),b=u-12,D=this.windowFromMs===null||this.windowFromMs===void 0?null:k(this.windowFromMs),ne=this.windowToMs===null||this.windowToMs===void 0?null:k(this.windowToMs),A=this.riseMs===null||this.riseMs===void 0?null:k(this.riseMs),fe=this.fallMsAbs===null||this.fallMsAbs===void 0?null:k(this.fallMsAbs);return o`
      <figure>
        <svg
          width=${r}
          height=${l}
          viewBox="0 0 ${r} ${l}"
          role="img"
          aria-label=${this.ariaLabel||d}
        >
          ${T.map(M=>S`<line
              class="gridline"
              x1=${c}
              y1=${R(M)}
              x2=${c+a.w}
              y2=${R(M)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${C?S`<path class="series" d=${C} vector-effect="non-scaling-stroke"></path>`:d}
          ${S`<line class="axis" x1=${c} y1=${u+a.h} x2=${c+a.w} y2=${u+a.h} vector-effect="non-scaling-stroke"></line>`}
          ${T.map(M=>S`<text x=${c-8} y=${R(M)+4} text-anchor="end"
              >${Math.round(M)}</text
            >`)}
          ${(this.ticks??[]).map(M=>{let ae=k(M),rt=gt(M,t,e);return S`<g>
              <line
                class="tick"
                x1=${ae}
                y1=${u+a.h}
                x2=${ae}
                y2=${u+a.h+4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${ae} y=${u+a.h+16} text-anchor="middle">
                ${q(M,t)?.slice(0,5)??""}
              </text>
              ${rt?S`<text x=${ae} y=${u+a.h+28} text-anchor="middle">${rt}</text>`:d}
            </g>`})}
          ${b!==null&&D!==null&&ne!==null?S`<line class="bracket" x1=${D} y1=${b} x2=${ne} y2=${b} vector-effect="non-scaling-stroke"></line>`:d}
          ${A!==null?S`<g>
                <line class="marker" x1=${A} y1=${u} x2=${A} y2=${u+a.h} vector-effect="non-scaling-stroke"></line>
                <text class="marker-caption" x=${A+8} y=${u-6}>${i(e,"result.on")}</text>
              </g>`:d}
          ${fe!==null?S`<g>
                <line class="marker" x1=${fe} y1=${u} x2=${fe} y2=${u+a.h} vector-effect="non-scaling-stroke"></line>
                <text class="marker-caption" x=${fe+8} y=${u-20}>${i(e,"result.off")}</text>
              </g>`:d}
        </svg>
      </figure>
    `}render(){return this.mode==="overlay"?this._overlay():this.mode==="absolute"?this._absolute():this._tile()}};customElements.get("pg-trace-chart")||customElements.define("pg-trace-chart",Gn);var _o=8,jn=class extends g{constructor(){super(...arguments);this._seq=0}static{this.properties={lang:{type:String},tz:{type:String},kind:{type:String},id:{type:String},evidence:{attribute:!1},disabled:{type:Boolean},pendingStart:{type:Number}}}static{this.styles=[m,h`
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
    `]}_occurrences(){let t=this.evidence?.data?.occurrences;return Array.isArray(t)?t:[]}_starts(){let e=[];for(let t of this._occurrences())typeof t.start_ms=="number"&&e.push(t.start_ms);return e}_dismissedCount(){let e=this.evidence?.data?.dismissed;return Array.isArray(e)?e.length:0}_ready(){return this.evidence!==null&&this.evidence!==void 0&&this.evidence.state==="ready"&&this.evidence.data!==null}get _state(){return ao(this.kind??"candidate",this.id??"")}refresh(){let e=this._state;e.starts.length===0||e.collapsed||this._load("refresh")}_onLoad(){if(this.disabled)return;let e=this._state;if(e.collapsed&&e.runs.size>0){Q(this.kind??"candidate",this.id??"",{...e,collapsed:!1}),this.requestUpdate();return}e.status==="loading"||e.status==="loading_more"||this._load("first")}_onMore(){this.disabled||this._state.status==="loading_more"||this._load("more")}_onHide(){Q(this.kind??"candidate",this.id??"",{...this._state,collapsed:!0}),this.requestUpdate()}_onView(e){let t=e.detail;Q(this.kind??"candidate",this.id??"",{...this._state,view:t==="overlay"?"overlay":"multiples"}),this.requestUpdate()}async _load(e){let t=v.hass,r=this.kind??"candidate",a=this.id??"";if(t===null||!a)return;let l=this._state,c=this._starts(),u;if(e==="first"?u=c.slice(0,_o):e==="more"?u=Za(c,Sn(l.starts,c).length):u=[...l.starts],u.length===0)return;let p=++this._seq;e==="more"?Q(r,a,{...l,status:"loading_more",failedKind:null}):e==="refresh"?Q(r,a,{...l,status:"loading",failedKind:null}):Q(r,a,{status:"loading",starts:u,runs:new Map,view:l.view,collapsed:!1,failedKind:null}),this.requestUpdate();try{let f=await ji(t,{kind:r,id:a},u);if(p!==this._seq)return;let _=this._state,k=e==="more"||e==="refresh"?new Map(_.runs):new Map;for(let T of f.traces)k.set(T.start_ms,T);let R=e==="more"?[..._.starts,...u]:u;Q(r,a,{status:"ready",starts:R,runs:k,view:_.view,collapsed:!1,failedKind:null})}catch{if(p!==this._seq)return;Q(r,a,{...this._state,status:"error",failedKind:e})}this.requestUpdate()}_onRetry(){this.disabled||this._load(this._state.failedKind??"first")}_domain(e){let t=0,r=0;for(let a of e){if(!a.trace)continue;let l=Je(a.trace);l.length>0&&(t=Math.max(t,l[l.length-1].t)),a.trace.max_w!==null&&(r=Math.max(r,a.trace.max_w))}return{spanMs:se(t),maxW:se(r)}}_orderedRuns(e){return Sn(e.starts,this._starts()).map(t=>e.runs.get(t)).filter(t=>t!==void 0)}_caption(e,t,r){let a=x(t.start_ms,this.tz,e)??i(e,"common.na"),l=P(t.dur_s??r?.dur_s??null)??i(e,"common.na"),c=H(r?.step_w??null)??i(e,"common.na");return{when:a,duration:l,step:c}}_tile(e,t,r,a){let{when:l,duration:c,step:u}=this._caption(e,t,r),p=t.trace?.max_w??null,f=i(e,"traces.tile_label",{when:l,duration:c,step:u,peak:`${p??i(e,"common.na")} W`}),_=t.state==="ok"&&t.trace!==null,y=t.trace!==null&&t.trace.gaps>0,k=t.dur_s??r?.dur_s??null,R=t.start_ms===this.pendingStart;return o`
      <figure class="tile">
        ${_&&t.trace?o`<pg-trace-chart
              .trace=${t.trace}
              .spanMs=${a.spanMs}
              .maxW=${a.maxW}
              .fallMs=${k===null?null:k*1e3}
              .ariaLabel=${f}
            ></pg-trace-chart>`:o`<svg class="aged" width="100%" height="96" role="img" aria-label=${f}>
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
          <span class="meta">${c} · ${u}</span>
          ${y?o`<span class="gaps">${i(e,"traces.gaps")}</span>`:d}
          ${_?d:o`<span class="gaps">${i(e,"traces.aged_tile")}</span>`}
        </figcaption>
        <pg-button
          class="footer"
          variant="text"
          focus="inset"
          data-tile=${t.start_ms}
          .label=${R?i(e,"occ.dismiss_pending"):i(e,"occ.dismiss")}
          .ariaLabel=${i(e,"occ.dismiss_aria",{when:l})}
          .disabled=${this.disabled===!0||R}
          @click=${()=>this._dismiss(t,r)}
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
      <div class="actions">${this._loadButton(e,t)}</div>`}_placeholders(){let e=Array.from({length:_o},()=>o`<div class="placeholder" aria-hidden="true"></div>`);return o`<div class="grid" aria-busy="true">
      <span class="visually-hidden">${i(this.lang??"en","common.loading")}</span>
      ${e}
    </div>`}_populated(e,t,r,a,l){let c=r.filter(b=>b.state==="ok"&&b.trace!==null),u=r.length>0&&c.length===0,p=this._domain(c),f=t.status==="loading"||t.status==="loading_more",_=i(e,"traces.shown",{shown:r.length,total:l}),y=ja(l,r.length);if(u)return o`${this._header(e)}
        <p class="note pg-body">${i(e,"traces.aged_all")}</p>
        <div class="actions">
          <pg-button
            variant="text"
            .label=${i(e,"traces.hide")}
            .disabled=${this.disabled===!0}
            @click=${this._onHide}
          ></pg-button>
        </div>`;let k=new Map;for(let b of a)typeof b.start_ms=="number"&&k.set(b.start_ms,b);let R=[{value:"multiples",label:i(e,"traces.view_multiples")},{value:"overlay",label:i(e,"traces.view_overlay")}],T=i(e,"traces.overlay_label",{n:c.length,peak:p.maxW}),B=i(e,"traces.scale",{x:P(p.spanMs/1e3)??i(e,"common.na"),y:p.maxW}),C=[...c].reverse();return o`${this._header(e)}
      ${t.status==="error"?o`<p class="note pg-body">${i(e,"traces.error")}</p>
            <pg-button
              variant="text"
              .label=${i(e,"error.retry")}
              .disabled=${this.disabled===!0}
              @click=${this._onRetry}
            ></pg-button>`:d}
      <div class="view" aria-busy=${f?"true":d}>
        <pg-segmented
          .options=${R}
          .value=${t.view}
          .ariaLabel=${i(e,"traces.heading")}
          .disabled=${this.disabled===!0}
          @pg-change=${this._onView}
        ></pg-segmented>
      </div>
      <p class="shown pg-label">${_}</p>
      ${t.view==="multiples"?o`<p class="scale pg-label">${B}</p>
            <div class="grid">
              ${r.map(b=>this._tile(e,b,k.get(b.start_ms),p))}
            </div>`:o`<div class="grid">
            <pg-trace-chart
              mode="overlay"
              .traces=${C}
              .spanMs=${p.spanMs}
              .maxW=${p.maxW}
              .lang=${e}
              .ariaLabel=${T}
            ></pg-trace-chart>
          </div>
          <p class="note pg-label">${i(e,"traces.overlay_dismiss_hint")}</p>`}
      <div class="actions">
        ${y>0?o`<pg-button
              variant="outlined"
              .label=${t.status==="loading_more"?i(e,"traces.loading_more"):L(e,"traces.more",y)}
              .disabled=${this.disabled===!0||t.status==="loading_more"}
              @click=${this._onMore}
            ></pg-button>`:o`<span class="note pg-label">${L(e,"traces.all",l)}</span>`}
        <pg-button
          variant="text"
          .label=${i(e,"traces.hide")}
          .disabled=${this.disabled===!0}
          @click=${this._onHide}
        ></pg-button>
      </div>
      ${this._dismissedCount()>0?o`<p class="note pg-label">
            ${L(e,"traces.dismissed_note",this._dismissedCount())}
          </p>`:d}`}render(){let e=this.lang??"en",t=this.disabled===!0;if(!this._ready())return o`${this._header(e)}
        <div class="actions">${this._loadButton(e,!0)}</div>
        <p class="note pg-label">${i(e,"traces.need_evidence")}</p>`;let r=this._occurrences(),a=this._starts(),l=this._dismissedCount();if(a.length===0)return l>0?o`${this._header(e)}
          <div class="actions">${this._loadButton(e,!0)}</div>
          <p class="note pg-body">${i(e,"traces.all_dismissed")}</p>
          <p class="note pg-label">
            ${L(e,"traces.dismissed_note",l)}
          </p>`:o`${this._header(e)}
        <div class="actions">${this._loadButton(e,!0)}</div>
        <p class="note pg-body">${i(e,"traces.none")}</p>`;let c=this._state,u=this._orderedRuns(c);return c.status==="idle"||c.collapsed&&c.runs.size>0?this._initial(e,t):c.status==="loading"&&u.length===0?o`${this._header(e)}${this._placeholders()}`:c.status==="error"&&u.length===0?o`${this._header(e)}
        <p class="note pg-body">${i(e,"traces.error")}</p>
        <pg-button
          variant="text"
          .label=${i(e,"error.retry")}
          .disabled=${t}
          @click=${this._onRetry}
        ></pg-button>`:u.length===0?l>0?o`${this._header(e)}
          <div class="actions">${this._loadButton(e,t)}</div>
          <p class="note pg-body">${i(e,"traces.no_loaded_runs")}</p>
          <p class="note pg-label">
            ${L(e,"traces.dismissed_note",l)}
          </p>`:o`${this._header(e)}
        <div class="actions">${this._loadButton(e,t)}</div>
        <p class="note pg-body">${i(e,"traces.none")}</p>`:this._populated(e,c,u,r,a.length)}};customElements.get("pg-traces")||customElements.define("pg-traces",jn);var Zn=class extends g{constructor(){super(...arguments);this._hintButtonHadFocus=!1;this._focusedHintAction=null}static{this.properties={lang:{type:String},row:{attribute:!1},evidence:{attribute:!1},tz:{type:String},checking:{type:Boolean},visibleCount:{type:Number},mergeTargets:{attribute:!1},disabled:{type:Boolean},pendingStart:{type:Number},pendingRestoreId:{type:String},offline:{type:Boolean}}}static{this.styles=[m,h`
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

        /* The S61 hint buttons stack full width below 600 px container width. */
        .resembles-actions {
          flex-direction: column;
        }

        .resembles-actions pg-button {
          width: 100%;
        }
      }

      /* The S61 resemblance block: 16 px below the actions row, neutral. */
      .resembles {
        margin-top: 16px;
      }

      .resembles-title {
        display: block;
        font-weight: 500;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
      }

      /* The S61 figures table: a real table, tabular figures, end-aligned values. */
      .resembles-table {
        width: 100%;
        margin-top: 8px;
        table-layout: auto;
        border-collapse: collapse;
        font-variant-numeric: tabular-nums;
      }

      .resembles-table th,
      .resembles-table td {
        padding-block: 8px;
        padding-inline-start: 16px;
        text-align: start;
      }

      .resembles-table th:first-child,
      .resembles-table td:first-child {
        padding-inline-start: 0;
      }

      .resembles-table thead th {
        color: var(--pg-text-2);
        border-bottom: 1px solid var(--pg-divider);
      }

      .resembles-table tbody tr {
        border-bottom: 1px solid var(--pg-divider);
      }

      .resembles-table tbody tr:last-child {
        border-bottom: none;
      }

      .resembles-table .row-head {
        color: var(--pg-text-2);
      }

      .resembles-table .value {
        text-align: end;
        white-space: nowrap;
      }

      .resembles-table .fig {
        white-space: nowrap;
      }

      /* The mini-labels carry the column header text on each value line in the
         narrow reflow; hidden while the table holds its columns (S61). */
      .resembles-table .mini {
        display: none;
      }

      .resembles-note {
        display: block;
        margin-top: 8px;
        color: var(--pg-text-2);
      }

      .resembles-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
      }

      .resembles-actions pg-button {
        min-width: 0;
      }

      /* Below 540 px container width the 3-column table cannot hold its longest
         content in the notice text width: restyle the same table as stacked
         blocks, keep the thead for assistive technology and show the aria-hidden
         mini-labels on each value line (S61). */
      @container (max-width: 539px) {
        .resembles-table,
        .resembles-table thead,
        .resembles-table tbody,
        .resembles-table tr,
        .resembles-table th,
        .resembles-table td {
          display: block;
        }

        .resembles-table thead {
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

        .resembles-table tbody tr {
          margin-top: 8px;
          border-bottom: none;
        }

        .resembles-table tbody tr:first-child {
          margin-top: 0;
        }

        .resembles-table .value {
          display: flex;
          flex-wrap: wrap;
          column-gap: 8px;
          margin-top: 4px;
          padding-inline-start: 0;
          text-align: start;
          white-space: normal;
        }

        .resembles-table .mini {
          display: inline;
          color: var(--pg-text-2);
        }
      }

      /* The table keeps its row hairlines under forced colours (S61). */
      @media (forced-colors: active) {
        .resembles-table thead th,
        .resembles-table tbody tr {
          border-color: CanvasText;
        }
      }
    `]}refreshTraces(){this.renderRoot.querySelector("pg-traces")?.refresh?.()}_tracesEl(){return this.renderRoot.querySelector("pg-traces")}focusTile(e){this._tracesEl()?.focusTile(e)}focusTracesHeading(){this._tracesEl()?.focusHeading()}focusAction(e){let t=this.renderRoot.querySelector(`pg-button[data-action="${e}"]`);if(!t)return;(t.shadowRoot?.querySelector("button")??t).focus()}_evidenceEl(){return this.renderRoot.querySelector("pg-evidence")}focusRun(e){this._evidenceEl()?.focusRun(e)}focusHeading(){this._evidenceEl()?.focusHeading()}focusRestore(e){this._evidenceEl()?.focusRestore(e)}focusDisclosure(){this._evidenceEl()?.focusDisclosure()}_emitAction(e){this.dispatchEvent(new CustomEvent("pg-action",{detail:e,bubbles:!0,composed:!0}))}_chips(e,t){let r=this.row,a=[];if((r.status==="preview"||r.status==="capture_preview")&&a.push(o`<pg-chip preview .label=${i(e,"chip.preview")}></pg-chip>`),r.status==="capture_preview"&&a.push(o`<pg-chip .label=${i(e,"chip.capture")}></pg-chip>`),t.kind!=="none"&&a.push(o`<pg-chip .label=${et(t,e)}></pg-chip>`),t.showOverlapsChip&&r.overlaps!==null){let l=r.overlaps.device?i(e,"chip.overlaps",{device:r.overlaps.device}):i(e,"chip.overlaps_unknown");a.push(o`<pg-chip .label=${l}></pg-chip>`)}return r.similar_dismissed&&a.push(o`<pg-chip .label=${i(e,"chip.similar_dismissed")}></pg-chip>`),r.aliases_count>0&&a.push(o`<pg-chip .label=${i(e,"chip.merged",{n:r.aliases_count})}></pg-chip>`),r.plug_session_active&&a.push(o`<pg-chip .label=${i(e,"chip.plug_session")}></pg-chip>`),a}_resemblesBlock(e,t){if(t.kind==="none")return d;let r=oo(t,e),a=lo(this.row,e),l=i(e,"resembles.col_this"),c=t.device??i(e,"resembles.col_device_unknown"),u=t.device??i(e,"resembles.device_generic");return o`<div class="resembles">
      <pg-notice class="resembles-notice">
        <span class="resembles-title pg-body">${et(t,e)}</span>
        <table
          class="resembles-table"
          role="table"
          aria-label=${i(e,"resembles.table_label",{device:u})}
        >
          <thead role="rowgroup">
            <tr role="row">
              <th role="columnheader" scope="col"></th>
              <th role="columnheader" scope="col" class="pg-term">${l}</th>
              <th role="columnheader" scope="col" class="pg-term">
                ${c}
              </th>
            </tr>
          </thead>
          <tbody role="rowgroup">
            <tr role="row">
              <th role="rowheader" scope="row" class="row-head pg-term">
                ${i(e,"profile.step")}
              </th>
              <td role="cell" class="value">
                <span class="mini pg-label" aria-hidden="true">${l}</span>
                <span class="fig pg-body">${a.thisStep}</span>
              </td>
              <td role="cell" class="value">
                <span class="mini pg-label" aria-hidden="true">${c}</span>
                <span class="fig pg-body">${a.otherStep}</span>
              </td>
            </tr>
            <tr role="row">
              <th role="rowheader" scope="row" class="row-head pg-term">
                ${i(e,"profile.duration")}
              </th>
              <td role="cell" class="value">
                <span class="mini pg-label" aria-hidden="true">${l}</span>
                <span class="fig pg-body">${a.thisDuration}</span>
              </td>
              <td role="cell" class="value">
                <span class="mini pg-label" aria-hidden="true">${c}</span>
                <span class="fig pg-body">${a.otherDuration}</span>
              </td>
            </tr>
          </tbody>
        </table>
        <span class="resembles-note pg-label">${i(e,"resembles.note")}</span>
      </pg-notice>
      <div class="resembles-actions">
        <pg-button
          data-action="resembles-compare"
          variant="text"
          .label=${r.compare}
          .disabled=${this.disabled}
          @click=${()=>this._emitAction("compare-resembles")}
        ></pg-button>
        ${t.canMerge?o`<pg-button
              data-action="resembles-merge"
              variant="text"
              .label=${r.merge}
              .disabled=${this.disabled}
              @click=${()=>this._emitAction("merge-resembles")}
            ></pg-button>`:d}
      </div>
    </div>`}_figures(e){let t=i(e,"common.na"),r=this.row;if(r.status==="capture_preview")return r.examples===null?t:L(e,"detail.examples",r.examples);let a=pe(e,r.share_train)??t;return r.status==="validated"?i(e,"detail.share_validated",{train:a,val:pe(e,r.share_val)??t}):i(e,"detail.share_preview",{train:a})}_outcome(e){let t=this.row.merge_outcome;if(t==null)return d;let r=i(e,"common.na"),a=t.target_name?i(e,"mrg.out.title",{device:t.target_name}):i(e,"mrg.out.title_noname"),l=i(e,wa(t.reason),{code:t.reason??r}),c=x(t.at_ms,this.tz,e)??r,p=t.reason==="gate_failed"||t.reason==="ab_failed"||t.reason==="retention_failed"?`${c} · ${i(e,"mrg.out.scores",{current:E(e,t.current_S,4)??r,new:E(e,t.new_S,4)??r})}`:c;return o`<pg-notice class="outcome">
      <span class="outcome-title pg-body">${a}</span>
      <span class="outcome-reason pg-body">${l}</span>
      <span class="outcome-meta pg-label">${p}</span>
    </pg-notice>`}willUpdate(){let t=this.renderRoot.activeElement?.getAttribute("data-action")??"";this._hintButtonHadFocus=t.startsWith("resembles-"),this._focusedHintAction=this._hintButtonHadFocus?t:null}updated(){if(!this._hintButtonHadFocus)return;let e=this.row?Qe(this.row,this.mergeTargets??[]):null,t=this._focusedHintAction;this._hintButtonHadFocus=!1,this._focusedHintAction=null,(!e||e.kind==="none"||t==="resembles-merge"&&!e.canMerge)&&this.renderRoot.querySelector("h2")?.focus()}render(){if(!this.row)return d;let e=this.lang??"en",t=Qe(this.row,this.mergeTargets??[]),r=this._chips(e,t),a=this.row.status!=="validated";return o`
      <div class="cards">
        <section class="card">
          <h2 class="name pg-display" tabindex="-1">
            ${this.row.name??i(e,"candidate.unnamed")}
          </h2>
          ${r.length?o`<div class="chips">${r}</div>`:d}
          ${this._outcome(e)}
          <p class="figures pg-body">${this._figures(e)}</p>
          ${a?o`<p class="preview-note pg-label">
                ${i(e,"detail.preview_note")}
              </p>`:d}
          <div class="actions">
            ${this.row.confirmable?o`<pg-button
                  class="confirm"
                  data-action="confirm"
                  variant="filled"
                  .label=${i(e,"action.confirm")}
                  .disabled=${this.disabled}
                  @click=${()=>this._emitAction("confirm")}
                ></pg-button>`:d}
            <pg-button
              data-action="rename"
              variant="outlined"
              .label=${i(e,"action.rename")}
              .disabled=${this.disabled}
              @click=${()=>this._emitAction("rename")}
            ></pg-button>
            ${Ta(this.visibleCount??0)?o`<pg-button
                  data-action="merge"
                  variant="outlined"
                  .label=${i(e,"action.merge")}
                  .disabled=${this.disabled}
                  @click=${()=>this._emitAction("merge")}
                ></pg-button>`:d}
            ${this.row.kind==="switched"&&(this.mergeTargets??[]).length>0?o`<pg-button
                  data-action="merge-device"
                  variant="outlined"
                  .label=${i(e,"action.merge_device")}
                  .disabled=${this.disabled}
                  @click=${()=>this._emitAction("merge-device")}
                ></pg-button>`:d}
            <pg-button
              data-action="compare"
              variant="outlined"
              .label=${i(e,"action.compare")}
              .disabled=${this.disabled}
              @click=${()=>this._emitAction("compare")}
            ></pg-button>
            <pg-button
              data-action="dismiss"
              variant="outlined"
              .label=${i(e,"action.dismiss")}
              .disabled=${this.disabled}
              @click=${()=>this._emitAction("dismiss")}
            ></pg-button>
          </div>
          ${this._resemblesBlock(e,t)}
        </section>
        <section class="card">
          <pg-traces
            .lang=${e}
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
            .lang=${e}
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
    `}};customElements.get("pg-candidate-detail")||customElements.define("pg-candidate-detail",Zn);var Yn=class s extends g{constructor(){super(...arguments);this._chartWidth=0;this._ro=null;this._observed=null;this._bandPatternId=`pg-band-${s._bandSeq+=1}`}static{this.properties={lang:{type:String},tz:{type:String},a:{attribute:!1},b:{attribute:!1},diff:{attribute:!1},stepComparable:{type:Boolean},loading:{type:Boolean},error:{type:String},disabled:{type:Boolean}}}static{this._bandSeq=0}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure()))}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null,this._observed=null}updated(){let e=this.renderRoot.querySelector("figure.chart");e&&this._ro&&e!==this._observed&&(this._ro.disconnect(),this._ro.observe(e),this._observed=e),this._measure()}_measure(){let e=this.renderRoot.querySelector("figure.chart"),t=e?Math.round(e.getBoundingClientRect().width):0;t!==this._chartWidth&&(this._chartWidth=t,this.requestUpdate())}static{this.styles=[m,h`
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
    `]}_emit(e){this.dispatchEvent(new CustomEvent(e,{bubbles:!0,composed:!0}))}_name(e){let t=this.lang??"en";return e?.name??i(t,"candidate.unnamed")}_stateKey(e){return e===null?null:e.state==="none"?"compare.state_none":e.state==="pending"?"compare.state_pending":e.state==="failed"?"compare.state_failed":null}_sideBox(e,t,r){let a=this._name(r),l=this._stateKey(r);return o`
      <div class="side">
        <div class="side-head">
          <span class="badge pg-label" aria-hidden="true">${t}</span>
          <h4 class="side-name pg-heading">${a}</h4>
        </div>
        <div class="chips">
          <pg-chip
            .label=${i(e,r?.kind==="device"?"compare.kind_device":"compare.kind_candidate")}
          ></pg-chip>
          <pg-chip
            .label=${i(e,r?.type==="program"?"kind.program":"kind.switched")}
          ></pg-chip>
        </div>
        ${l?o`<p class="state-line pg-body">
              ${i(e,l,{name:a})}
              ${r?.state==="pending"?o`<pg-button
                    variant="text"
                    .label=${i(e,"evidence.pending_action")}
                    .disabled=${this.disabled}
                    @click=${()=>this._emit("pg-reread")}
                  ></pg-button>`:d}
            </p>`:d}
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
    `}_magnitude(e,t){return t==="step_w"?r=>`${ue(r)} W`:t==="dur_s"?r=>P(r):t==="wh_per_run"||t==="wh_per_day"?r=>U(e,r):t==="gap_s"?r=>Fe(r):r=>E(e,r,1)}_sideValue(e,t,r){let a=i(e,"common.na");if(r===null)return a;let l=r[t];return l==null?a:t==="step_w"?H(l)??a:t==="dur_s"?P(l)??a:t==="wh_per_run"||t==="wh_per_day"?U(e,l)??a:t==="gap_s"?Fe(l)??a:E(e,l,1)??a}_diffValue(e,t){let r=i(e,"common.na");if(t==="step_w"&&!this.stepComparable)return i(e,"compare.not_comparable");let a=this.diff?this.diff[t]:null;return a==null?r:ht(e,a,this._magnitude(e,t))??r}_metrics(){return[{key:"step_w",label:"profile.step"},{key:"dur_s",label:"profile.duration"},{key:"wh_per_run",label:"profile.per_run"},{key:"wh_per_day",label:"profile.per_day"},{key:"runs_per_day",label:"compare.runs_per_day"},{key:"gap_s",label:"rhythm.gap"}]}_pattern(e,t){let r=i(e,"common.na");if(t===null)return{tod:r,weekdays:r};let a=t.tod===null?r:`${ye(t.tod.from_min)??r}–${ye(t.tod.to_min)??r}`,l=t.weekdays.length===0?r:ie(e,t.weekdays);return{tod:a,weekdays:l}}_diffCard(e){return o`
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
          ${this._metrics().map(t=>{let r=o`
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
            `;return t.key==="step_w"&&!this.stepComparable?o`${r}
                <p class="step-note pg-label">
                  ${i(e,"compare.step_note")}
                </p>`:r})}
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
    `}_patternRow(e,t,r){return o`
      <div class="p-row" role="row">
        <span class="m-name pg-term" role="rowheader">${i(e,t)}</span>
        <span class="num pg-body" role="cell"
          ><span class="tag" aria-hidden="true">A</span
          >${this._pattern(e,this.a)[r]}</span
        >
        <span class="num pg-body" role="cell"
          ><span class="tag" aria-hidden="true">B</span
          >${this._pattern(e,this.b)[r]}</span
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
    </svg>`}_legendLine(e,t,r,a){let l=this._name(r),c,u;return a===null?(c="compare.no_trace",u={}):a.n<=1?(c="compare.legend.one",u={side:t,name:l}):(c="compare.legend.other",u={side:t,name:l,n:a.n}),o`<span class="legend-item pg-label">
      ${this._lineSample(t)} ${i(e,c,u)}
      ${a!==null&&a.p10===null?o`<span class="legend-note">${i(e,"compare.no_band")}</span>`:d}
    </span>`}_legend(e){let t=this.a?.trace??null,r=this.b?.trace??null,a=this._hasBand(t)||this._hasBand(r);return o`
      <div class="legend" role="list">
        ${this._legendLine(e,"A",this.a,t)}
        ${this._legendLine(e,"B",this.b,r)}
      </div>
      ${a?o`<div class="legend band-legend" role="list">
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
          </div>`:d}
    `}_medianPath(e,t,r){let a=e.median.map((l,c)=>l===null?null:{x:t(En(e,c)),y:r(l)});return me(a)}_bandD(e,t,r){return Ja(e.p10??[],e.p90??[],a=>t(Ya(e,a)),r)}_chart(e){let t=this.a?.trace??null,r=this.b?.trace??null,a=Math.max(1,this._chartWidth),l=a>=540?240:200,c=Math.max(1,a-K.left-K.right),u=l-K.top-K.bottom,p=K.left,f=K.top,_=t?Ln(t):0,y=r?Ln(r):0,k=se(Math.max(_,y,1)*1.1),R=Math.max(Rn(t?.p90??t?.median??null)??0,Rn(r?.p90??r?.median??null)??0,1),T=se(R),B=a>=540?4:3,C=A=>p+A/k*c,b=A=>f+u-Math.min(1,Math.max(0,A/T))*u,D=ge(T,B),ne=$t(k,c);return o`
      <figure class="chart">
        <svg
          width=${a}
          height=${l}
          viewBox="0 0 ${a} ${l}"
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
          ${D.map(A=>S`<line
              class="gridline"
              x1=${p}
              y1=${b(A)}
              x2=${p+c}
              y2=${b(A)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${t&&this._hasBand(t)?S`<path class="band-a" d=${this._bandD(t,C,b)}></path>`:d}
          ${r&&this._hasBand(r)?S`<path
                class="band-b"
                fill=${`url(#${this._bandPatternId})`}
                d=${this._bandD(r,C,b)}
              ></path>`:d}
          ${t?S`<path
                class="line-a"
                d=${this._medianPath(t,C,b)}
                vector-effect="non-scaling-stroke"
              ></path>`:d}
          ${r?S`<path
                class="line-b"
                d=${this._medianPath(r,C,b)}
                vector-effect="non-scaling-stroke"
              ></path>`:d}
          <line class="axis" x1=${p} y1=${f} x2=${p} y2=${f+u} vector-effect="non-scaling-stroke"></line>
          <line class="axis" x1=${p} y1=${f+u} x2=${p+c} y2=${f+u} vector-effect="non-scaling-stroke"></line>
          <text x=${p-8} y=${f-6} text-anchor="end">${i(e,"chart.unit")}</text>
          ${D.map(A=>S`<text x=${p-8} y=${b(A)+4} text-anchor="end"
              >${E(e,A,T<10?1:0)}</text
            >`)}
          ${ne.ticks.map(A=>S`<g>
              <line
                class="tick"
                x1=${C(A)}
                y1=${f+u}
                x2=${C(A)}
                y2=${f+u+4}
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${C(A)} y=${f+u+16} text-anchor="middle"
                >${St(A,ne.unit,e)}</text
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
      <div class="cards" aria-busy=${this.loading?"true":d}>
        ${this.loading?o`<span class="visually-hidden">${i(e,"common.loading")}</span>`:d}
        ${this._headerCard(e)}
        ${this.error!==null?this._errorCard(e):o`${this._chartCard(e)}
              ${this.loading?this._loadingCard3(e):this._diffCard(e)}`}
      </div>
    `}};customElements.get("pg-compare")||customElements.define("pg-compare",Yn);var Jn=class extends g{static{this.properties={lang:{type:String},job:{attribute:!1}}}static{this.styles=[m,h`
      :host {
        display: block;
      }

      .label {
        margin: 0 0 8px;
        color: var(--pg-text-2);
      }

      .track {
        box-sizing: border-box;
        width: 100%;
        height: 8px;
        border: 1px solid var(--pg-control-border);
        border-radius: 4px;
        overflow: hidden;
        background: var(--pg-chip);
      }

      .fill {
        height: 100%;
        width: var(--pg-fill, 0%);
        background: var(--pg-accent);
      }
    `]}updated(){let n=this.renderRoot.querySelector(".track");if(n===null)return;let e=this.job===null?null:da(this.job),t=e===null?0:e*100;n.style.setProperty("--pg-fill",`${t}%`)}render(){let n=this.job;if(n===null)return d;let e=this.lang??"en",{key:t,params:r}=la(n),a=i(e,t,r);return o`
      <p class="label pg-label">${a}</p>
      <div
        class="track"
        role="progressbar"
        aria-valuemin="0"
        aria-valuemax=${n.days??d}
        aria-valuenow=${n.day??d}
        aria-valuetext=${a}
      >
        <div class="fill"></div>
      </div>
    `}};customElements.get("pg-progress")||customElements.define("pg-progress",Jn);var Xn=class extends g{constructor(){super(...arguments);this._onCancel=()=>this._emit("pg-backfill-cancel");this._onReview=()=>this._emit("pg-backfill-review");this._onRetry=()=>this._emit("pg-backfill-retry");this._onRerun=()=>this._emit("pg-backfill-rerun");this._onRemoveOpen=()=>this._emit("pg-backfill-remove-open")}static{this.properties={lang:{type:String},tz:{type:String},block:{attribute:!1},state:{attribute:!1},pending:{type:String},offline:{type:Boolean}}}static{this.styles=[m,h`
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

      .progress {
        margin-top: 8px;
      }

      .chips {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
      }

      .grid {
        display: grid;
        grid-template-columns: 1fr;
        gap: 4px 24px;
        margin: 8px 0 0;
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
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      pg-notice {
        margin-top: 8px;
      }

      .actions {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 16px;
      }

      /* Actions are auto width and left-aligned; full width below 600 px. */
      .actions pg-button {
        max-width: 100%;
      }

      @container (max-width: 599px) {
        .actions {
          flex-direction: column;
        }

        .actions pg-button {
          width: 100%;
        }
      }
    `]}_card(){return vt(this.block,this.state)}_record(){return this.state?.record??this.block?.record??null}_emit(e){this.offline||this.dispatchEvent(new CustomEvent(e,{bubbles:!0,composed:!0}))}_row(e,t,r){return o`<div>
      <dt class="pg-term">${i(e,t)}</dt>
      <dd class="pg-body">${r}</dd>
    </div>`}_recordRows(e,t){let r=i(e,"common.na");return o`<dl class="grid">
      ${this._row(e,"bkf.card.range",O(t.range_start_ms,t.range_end_ms,this.tz,e)??r)}
      ${this._row(e,"bkf.card.written",x(t.written_at_ms,this.tz,e)??r)}
      ${this._row(e,"bkf.card.total",i(e,"bkf.kwh",{kwh:E(e,t.total_kwh,2)??r}))}
    </dl>`}_running(e){let t=this.state?.job??null,r=this._record();return o`<section class="card">
      <h3 class="heading pg-heading">${i(e,"bkf.card.heading_job")}</h3>
      ${t?o`<pg-progress
            class="progress"
            .lang=${e}
            .job=${t}
          ></pg-progress>`:d}
      ${r?this._recordRows(e,r):d}
      <div class="actions">
        <pg-button
          variant="outlined"
          .label=${i(e,this.pending==="cancel"?"bkf.job.cancelling":"bkf.job.cancel")}
          .disabled=${this.offline||this.pending==="cancel"}
          @click=${this._onCancel}
        ></pg-button>
      </div>
    </section>`}_ready(e){let t=i(e,"common.na"),r=this.state?.preview??null,a=r?E(e,r.total_kwh,2)??t:t,l=r?r.days_covered:0;return o`<section class="card">
      <h3 class="heading pg-heading">${i(e,"bkf.card.heading")}</h3>
      <p class="body pg-body">
        ${i(e,"bkf.card.ready",{kwh:a,days:l})}
      </p>
      <div class="actions">
        <pg-button
          variant="outlined"
          .label=${i(e,"bkf.card.review")}
          .disabled=${this.offline}
          @click=${this._onReview}
        ></pg-button>
      </div>
    </section>`}_terminal(e,t){let r=t==="failed"?"bkf.card.failed":"bkf.card.cancelled";return o`<section class="card">
      <h3 class="heading pg-heading">${i(e,"bkf.card.heading")}</h3>
      <p class="body pg-body">${i(e,r)}</p>
      <div class="actions">
        <pg-button
          variant="outlined"
          .label=${i(e,"bkf.card.retry")}
          .disabled=${this.offline}
          @click=${this._onRetry}
        ></pg-button>
      </div>
    </section>`}_recordCard(e,t){let r=this._record();if(r===null)return d;let a=r.entity_missing,l=a?i(e,"bkf.card.entity_missing"):"",c=t==="writing";return o`<section class="card">
      <h3 class="heading pg-heading">${i(e,"bkf.card.heading")}</h3>
      <div class="chips">
        ${c?o`<pg-chip .label=${i(e,"bkf.chip.unverified")}></pg-chip>`:r.stale?o`<pg-chip .label=${i(e,"bkf.chip.stale")}></pg-chip>`:d}
      </div>
      ${this._recordRows(e,r)}
      ${c?o`<pg-notice
            .label=${i(e,"bkf.card.unverified_note")}
          ></pg-notice>`:r.stale?o`<pg-notice .label=${i(e,"bkf.card.stale_note")}></pg-notice>`:d}
      ${a?o`<pg-notice .label=${i(e,"bkf.card.entity_missing")}></pg-notice>`:d}
      <div class="actions">
        ${c?d:o`<pg-button
              variant="outlined"
              .label=${i(e,"bkf.card.rerun")}
              .disabled=${this.offline||a}
              .description=${l}
              @click=${this._onRerun}
            ></pg-button>`}
        <pg-button
          variant="outlined"
          .label=${i(e,"bkf.card.remove")}
          .disabled=${this.offline||a}
          .description=${l}
          @click=${this._onRemoveOpen}
        ></pg-button>
      </div>
    </section>`}render(){let e=this._card();if(e==="none")return d;let t=this.lang??"en";return e==="running"?this._running(t):e==="ready"?this._ready(t):e==="failed"||e==="cancelled"?this._terminal(t,e):this._recordCard(t,e)}};customElements.get("pg-backfill-card")||customElements.define("pg-backfill-card",Xn);var Qn=class extends g{constructor(){super(...arguments);this._onRollback=(e,t)=>{this.dispatchEvent(new CustomEvent("pg-rollback-open",{detail:{v:e,undoes_merge:t},bubbles:!0,composed:!0}))}}static{this.properties={lang:{type:String},tz:{type:String},versions:{attribute:!1},activeV:{attribute:!1},disabled:{type:Boolean},offline:{type:Boolean}}}static{this.styles=[m,h`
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

      .lead {
        margin: 8px 0 16px;
        color: var(--pg-text);
      }

      .table {
        display: grid;
        gap: 8px;
      }

      .hrow {
        display: grid;
        grid-template-columns: 0.6fr 1.2fr 1.6fr 1.4fr max-content;
        gap: 8px;
        align-items: center;
        padding-block: 8px;
        color: var(--pg-text-2);
      }

      .rrow {
        display: grid;
        grid-template-columns: 0.6fr 1.2fr 1.6fr 1.4fr max-content;
        gap: 8px;
        align-items: center;
        min-height: 44px;
        padding-block: 8px;
        border-top: 1px solid var(--pg-divider);
      }

      .cell {
        min-width: 0;
        overflow-wrap: anywhere;
      }

      .c-version {
        font-weight: 500;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      .c-action {
        justify-self: end;
      }

      /* A zero-height wrap marker, present only in the narrow reflow: the
         labelled values wrap after it. Hidden at full width. */
      .brk {
        display: none;
      }

      .row-head {
        display: none;
      }

      .c-version-num {
        display: inline;
      }

      .note {
        margin: 8px 0 0;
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

      @container (max-width: 559px) {
        .hrow {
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
          display: block;
        }

        .rrow {
          display: flex;
          flex-wrap: wrap;
          gap: 4px;
          align-items: baseline;
          padding-block: 8px;
        }

        .c-version {
          order: 1;
        }

        .c-version-num {
          display: none;
        }

        .row-head {
          display: inline;
          margin-inline-end: 4px;
          color: var(--pg-text-2);
        }

        .c-state {
          order: 2;
          margin-inline-start: auto;
        }

        .brk {
          display: block;
          order: 3;
          flex-basis: 100%;
          height: 0;
        }

        .c-source {
          order: 4;
          color: var(--pg-text-2);
        }

        .c-source::after {
          content: " \u00b7 ";
          margin-inline: 4px;
        }

        .c-accepted {
          order: 5;
          color: var(--pg-text-2);
        }

        .c-action {
          order: 6;
          flex-basis: 100%;
          justify-self: start;
        }
      }

      @container (max-width: 599px) {
        .c-action pg-button {
          width: 100%;
        }
      }
    `]}focusHeading(){this.renderRoot.querySelector("h3.heading")?.focus()}render(){let e=this.lang??"en",t=ya(this.versions??[],this.activeV,e,this.tz);if(t.rows.length===0)return d;let r=i(e,"dev.versions.heading");return o`<section class="card">
      <h3 class="heading pg-heading" tabindex="-1">${r}</h3>
      <p class="lead pg-body">${i(e,"dev.versions.lead")}</p>
      <div class="table" role="table" aria-label=${r}>
        <div class="hrow pg-term" role="row">
          <span class="cell c-version" role="columnheader"
            >${i(e,"dev.versions.col.version")}</span
          >
          <span class="cell c-source" role="columnheader"
            >${i(e,"dev.versions.col.source")}</span
          >
          <span class="cell c-accepted" role="columnheader"
            >${i(e,"dev.versions.col.accepted")}</span
          >
          <span class="cell c-state" role="columnheader"
            >${i(e,"dev.versions.col.state")}</span
          >
          <span
            class="cell c-action visually-hidden"
            role="columnheader"
            >${i(e,"dev.versions.rollback")}</span
          >
        </div>
        ${t.rows.map(a=>{let l=i(e,a.ariaKey,{v:a.v}),c=!a.enabled||this.disabled||this.offline;return o`<div class="rrow pg-body" role="row">
            <span class="cell c-version" role="cell">
              <span class="row-head pg-label">${i(e,"dev.versions.row",{v:a.v})}</span>
              <span class="c-version-num">${a.v}</span>
            </span>
            <span class="cell c-source" role="cell">${i(e,a.sourceKey)}</span>
            <span class="cell c-accepted" role="cell">${a.acceptedText}</span>
            <span class="brk" aria-hidden="true"></span>
            <span class="cell c-state" role="cell">
              ${a.stateKey?o`<pg-chip .label=${i(e,a.stateKey)}></pg-chip>`:d}
            </span>
            <span class="cell c-action">
              <pg-button
                variant="text"
                .label=${i(e,"dev.versions.rollback")}
                .ariaLabel=${l}
                .disabled=${c}
                @click=${()=>{c||this._onRollback(a.v,a.undoes_merge)}}
              ></pg-button>
            </span>
          </div>`})}
      </div>
      ${t.onlyOne?o`<p class="note pg-label">${i(e,"dev.versions.only_one")}</p>`:d}
    </section>`}};customElements.get("pg-device-versions-card")||customElements.define("pg-device-versions-card",Qn);var er=class extends g{static{this.properties={lang:{type:String},tz:{type:String},drift:{attribute:!1}}}static{this.styles=[m,h`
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
    `]}render(){let n=this.lang??"en",e=i(n,"common.na"),t=ga(this.drift);return o`
      <div class="head">
        <h3 class="heading pg-heading">${i(n,"drift.heading")}</h3>
        ${t.detected?o`<pg-chip .label=${i(n,t.chip)}></pg-chip>`:d}
      </div>
      ${t.detected?o`
            <p class="body pg-body">
              ${t.reasonKey==="drift.reason.unknown"?i(n,t.reasonKey,{code:t.reasonCode??e}):i(n,t.reasonKey)}
            </p>
            ${this.drift.since_ms!==null?o`<p class="since pg-label">
                  ${i(n,"drift.since",{date:We(this.drift.since_ms,this.tz)??e})}
                </p>`:d}
          `:o`<p class="body pg-body">${i(n,t.bodyKey)}</p>`}
    `}};customElements.get("pg-drift")||customElements.define("pg-drift",er);var tr=class extends g{constructor(){super(...arguments);this._onOpen=()=>{this._undoable()&&this.dispatchEvent(new CustomEvent("pg-merge-undo-open",{bubbles:!0,composed:!0}))}}static{this.properties={lang:{type:String},tz:{type:String},undo:{attribute:!1},offline:{type:Boolean}}}static{this.styles=[m,h`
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
    `]}_undoable(){return this.undo!==null&&this.undo.state==="available"&&typeof this.undo.expect_v=="number"&&!this.offline}render(){let e=this.undo;if(e===null)return d;let t=this.lang??"en",r=i(t,"common.na"),a=e.merged_names??[],l=x(e.accepted_at_ms,this.tz,t)??r,c=a.length>0?"mrg.undo.body":"mrg.undo.body_nonames",u=e.state==="blocked_newer";return o`<section class="card">
      <h3 class="heading pg-heading">${i(t,"mrg.undo.heading")}</h3>
      <p class="body pg-body">${i(t,c,{when:l})}</p>
      ${a.length>0?o`<ul class="names" aria-label=${i(t,"mrg.undo.list_label")}>
            ${a.map(p=>o`<li class="pg-body"
                >${p||i(t,"candidate.unnamed")}</li
              >`)}
          </ul>`:d}
      <p class="hint pg-label">${i(t,"mrg.undo.hint")}</p>
      <div class="actions">
        <pg-button
          variant="outlined"
          .label=${i(t,"mrg.undo.open")}
          .disabled=${!this._undoable()}
          .description=${u?i(t,"mrg.undo.blocked"):""}
          @click=${this._onOpen}
        ></pg-button>
      </div>
    </section>`}};customElements.get("pg-merge-applied-card")||customElements.define("pg-merge-applied-card",tr);var nr=class extends g{constructor(){super(...arguments);this._onCheck=()=>{this.dispatchEvent(new CustomEvent("pg-check",{bubbles:!0,composed:!0}))}}static{this.properties={lang:{type:String},names:{attribute:!1},disabled:{type:Boolean}}}static{this.styles=[m,h`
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
            ${t.map(r=>o`<li class="pg-body"
                >${r||i(e,"candidate.unnamed")}</li
              >`)}
          </ul>`:d}
      <p class="hint pg-label">${i(e,"mrg.pend.outcome_hint")}</p>
      <div class="actions">
        <pg-button
          variant="text"
          .label=${i(e,"evidence.pending_action")}
          .disabled=${this.disabled}
          @click=${this._onCheck}
        ></pg-button>
      </div>
    </section>`}};customElements.get("pg-merge-pending-card")||customElements.define("pg-merge-pending-card",nr);function rr(s){return s===null||!Number.isFinite(s)?null:s}var ir=class extends g{static{this.properties={lang:{type:String},tz:{type:String},proposal:{attribute:!1},pending:{type:String},error:{type:String},offline:{type:Boolean}}}static{this.styles=[m,h`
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
    `]}_disabled(){return this.pending!=null||this.offline===!0}_emit(n){this.dispatchEvent(new CustomEvent(n,{bubbles:!0,composed:!0}))}_score(n,e){return E(n,e,4)??i(n,"common.na")}_change(n,e){return ht(n,e,t=>E(n,t,4))??i(n,"common.na")}_cell(n,e){return o`<div>
      <dt class="pg-term">${n}</dt>
      <dd class="pg-heading">${e}</dd>
    </div>`}_head(n){let e=va(this.proposal.source),t=i(n,e,{code:this.proposal.source??i(n,"common.na")});return o`<div class="head">
      <h3 class="heading pg-heading">${i(n,"prop.heading")}</h3>
      <pg-chip .label=${t}></pg-chip>
    </div>`}_scoreGroup(n){let e=fa(this.proposal),t=rr(e.active),r=rr(e.proposed),a=rr(e.change),l=i(n,"common.na"),c=_a(this.proposal.basis),u=i(n,c,{code:this.proposal.basis??l,days:this.proposal.holdout_days??l});return o`<div class="group">
      <h4 class="heading pg-heading">${i(n,"prop.score")}</h4>
      <dl class="scores">
        ${this._cell(i(n,"prop.active"),this._score(n,t))}
        ${this._cell(i(n,"prop.proposed"),this._score(n,r))}
        ${this._cell(i(n,"prop.change"),this._change(n,a))}
      </dl>
      <p class="basis pg-label">${u}</p>
    </div>`}_evRow(n,e,t){return o`<div>
      <dt class="pg-term">${e}</dt>
      <dd class="pg-body">${t??i(n,"common.na")}</dd>
    </div>`}_mergePreview(n){let e=this.proposal,t=i(n,"common.na"),r=[];if(typeof e.n_added_runs=="number"){let l=L(n,"prop.mrg.runs",e.n_added_runs),c=ba(n,e.added_first_ms,e.added_last_ms,this.tz);r.push(this._evRow(n,i(n,"prop.ev.added"),c===null?l:`${l} · ${c}`))}if(typeof e.n_already_counted=="number"&&r.push(this._evRow(n,i(n,"prop.mrg.dup"),L(n,"prop.mrg.runs",e.n_already_counted))),typeof e.kept_x=="number"||typeof e.kept_y=="number"){let l=typeof e.kept_x=="number"&&typeof e.kept_y=="number"?i(n,"prop.mrg.kept_value",{x:e.kept_x,y:e.kept_y}):t;r.push(this._evRow(n,i(n,"prop.mrg.kept"),l))}let a=typeof e.fit_cutoff_ms=="number";return a&&r.push(this._evRow(n,i(n,"prop.mrg.cutoff"),x(e.fit_cutoff_ms,this.tz,n))),r.length===0?d:o`<div class="group">
      <h4 class="heading pg-heading">${i(n,"prop.mrg.heading")}</h4>
      <dl class="preview">
        ${r}
      </dl>
      ${a?o`<p class="cutoff-note pg-label">
            ${i(n,"prop.mrg.cutoff_note",{days:e.holdout_days??t})}
          </p>`:d}
      <p class="mrg-checks pg-label">${i(n,"prop.mrg.checks")}</p>
    </div>`}_mergeNotices(n){let e=this.proposal,t=[];return e.plug_link_at_risk===!0&&t.push(o`<pg-notice .label=${i(n,"prop.mrg.plug_notice")}></pg-notice>`),e.multimodal===!0&&t.push(o`<pg-notice .label=${i(n,"prop.mrg.multimodal_notice")}></pg-notice>`),t.length?o`<div class="merge-notices">${t}</div>`:d}_evidenceGroup(n){let e=this.proposal,t=e.source==="merge",r=[this._evRow(n,i(n,"prop.ev.proposed_at"),x(e.proposed_at_ms,this.tz,n))];return t||r.push(this._evRow(n,i(n,"dev.val.cutoff"),x(e.trained_at_ms,this.tz,n))),e.source==="capture"&&r.push(this._evRow(n,i(n,"prop.ev.captures"),typeof e.capture_ids_n=="number"?String(e.capture_ids_n):null)),t&&Array.isArray(e.merged_names)&&e.merged_names.length>0&&r.push(this._evRow(n,i(n,"prop.ev.merged"),e.merged_names.join(", "))),o`<div class="group">
      <h4 class="heading pg-heading">${i(n,"prop.ev.heading")}</h4>
      <dl class="ev">
        ${r}
      </dl>
    </div>`}_actions(n){let e=this._disabled(),t=this.pending==="accept"?i(n,"prop.accept_pending"):i(n,"prop.accept"),r=this.pending==="discard"?i(n,"prop.discard_pending"):i(n,"prop.discard");return o`<div class="actions">
      <pg-button
        variant="filled"
        .label=${t}
        .disabled=${e}
        @click=${()=>this._emit("pg-proposal-accept")}
      ></pg-button>
      <pg-button
        variant="outlined"
        .label=${r}
        .disabled=${e}
        @click=${()=>this._emit("pg-proposal-discard")}
      ></pg-button>
    </div>`}render(){if(!this.proposal)return d;let n=this.lang??"en",e=this.proposal.source==="merge";return o`
      <section class="card">
        ${this._head(n)}
        <p class="intro pg-body">
          ${e?i(n,"prop.intro_merge"):i(n,"prop.intro")}
        </p>
        ${this._scoreGroup(n)}
        ${e?this._mergePreview(n):d}
        ${e?this._mergeNotices(n):d}
        ${this._evidenceGroup(n)}
        <pg-notice
          class="notice"
          .label=${i(n,"prop.validation_note")}
        ></pg-notice>
        <div class="hints pg-label">
          ${e?o`<p>${i(n,"prop.mrg.undo_hint")}</p>
                <p>${i(n,"prop.mrg.discard_hint")}</p>`:o`<p>${i(n,"prop.reversible")}</p>
                <p>${i(n,"prop.discard_hint")}</p>`}
        </div>
        ${this.error?o`<p class="alert pg-body" role="alert">
              ${i(n,"error.generic",{code:this.error})}
            </p>`:d}
        ${this._actions(n)}
      </section>
    `}};customElements.get("pg-proposal-card")||customElements.define("pg-proposal-card",ir);var sr=class extends g{static{this.properties={lang:{type:String},tz:{type:String},device:{attribute:!1},validation:{attribute:!1},drift:{attribute:!1},evidence:{attribute:!1},checking:{type:Boolean},disabled:{type:Boolean},proposal:{attribute:!1},proposalPending:{type:String},proposalError:{type:String},offline:{type:Boolean},pendingMerge:{attribute:!1},mergeUndo:{attribute:!1},pendingStart:{type:Number},pendingRestoreId:{type:String},backfill:{attribute:!1},backfillState:{attribute:!1},backfillPending:{type:String},versions:{attribute:!1},activeV:{attribute:!1},nameExpect:{attribute:!1}}}static{this.styles=[m,h`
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
    `]}_pct(n,e){let t=i(n,"common.na"),r=E(n,e,1);return r===null?t:`${r} %`}_emitAction(n){this.dispatchEvent(new CustomEvent("pg-action",{detail:n,bubbles:!0,composed:!0}))}_emitMergeOpen(){this.dispatchEvent(new CustomEvent("pg-merge-open",{bubbles:!0,composed:!0}))}_emitBackfillOpen(){this.dispatchEvent(new CustomEvent("pg-backfill-open",{bubbles:!0,composed:!0}))}_emitRenameOpen(){this.dispatchEvent(new CustomEvent("pg-device-rename-open",{bubbles:!0,composed:!0}))}_chips(n){let e=[o`<pg-chip .label=${i(n,$e(this.device))}></pg-chip>`];return this.device.drift&&e.push(o`<pg-chip .label=${i(n,"dev.chip.drift")}></pg-chip>`),e.push(o`<pg-chip
        .label=${i(n,this.device.kind==="program"?"kind.program":"kind.switched")}
      ></pg-chip>`),e}_header(n){let e=i(n,"common.na"),t=this._chips(n),r=this.device.unvalidated?o`<p class="figures pg-body">${i(n,"dev.figure.unvalidated")}</p>`:o`<p class="figures pg-body">
          ${i(n,"dev.figure.validated",{pct:E(n,this.device.error_pct,1)??e})}
        </p>`;return o`
      <section class="card">
        <h2 class="name pg-display" tabindex="-1">
          ${this.device.name??i(n,"candidate.unnamed")}
        </h2>
        <div class="chips">${t}</div>
        ${r}
        <div class="actions">
          <pg-button
            data-action="compare"
            variant="outlined"
            .label=${i(n,"action.compare")}
            .disabled=${this.disabled}
            @click=${()=>this._emitAction("compare")}
          ></pg-button>
          ${this.device.kind==="program"?d:o`<pg-button
                data-action="merge-device"
                variant="outlined"
                .label=${i(n,"mrg.dev.open")}
                .disabled=${this.disabled}
                @click=${()=>this._emitMergeOpen()}
              ></pg-button>`}
          <pg-button
            data-action="backfill"
            variant="outlined"
            .label=${i(n,"bkf.open")}
            .disabled=${this.disabled||this.offline}
            @click=${()=>this._emitBackfillOpen()}
          ></pg-button>
          <pg-button
            data-action="rename-device"
            variant="outlined"
            .label=${i(n,"dev.rename.open")}
            .disabled=${this.disabled||this.offline||!this.nameExpect}
            @click=${()=>this._emitRenameOpen()}
          ></pg-button>
        </div>
      </section>
    `}_validatedRow(n,e,t){return o`<div>
      <dt class="pg-term">${e}</dt>
      <dd class="pg-body">${t}</dd>
    </div>`}_excludedLine(n,e){return e>=1?o`<p class="excluded pg-label">${L(n,"val.excluded",e)}</p>`:d}_validationCard(n){let e=i(n,"common.na");if(this.device.unvalidated)return o`
        <section class="card">
          <div class="head">
            <h3 class="heading pg-heading">${i(n,"dev.val.heading")}</h3>
          </div>
          <h4 class="pg-heading">${i(n,"dev.val.unvalidated_heading")}</h4>
          <p class="body pg-body">${i(n,"dev.val.unvalidated_body")}</p>
          ${typeof this.device.split_pct=="number"?o`<p class="split pg-label">
                ${i(n,"dev.val.split",{pct:E(n,this.device.split_pct,1)??e})}
              </p>`:d}
          ${this._excludedLine(n,this.validation.excluded_n)}
        </section>
      `;let t=this.validation,r=this.device.via==="plug_session"?i(n,"dev.val.basis.plug_session",{from:x(t.session_from_ms,this.tz,n)??e,to:x(t.session_to_ms,this.tz,n)??e}):i(n,"dev.val.basis.class_holdout",{peers:t.peers??e,class:t.class??e}),a=this.device.via==="class_holdout"?o`
            ${this._validatedRow(n,i(n,"dev.val.nde"),E(n,t.nde,4)??e)}
            ${this._validatedRow(n,i(n,"dev.val.mae"),E(n,t.mae_w,1)===null?e:`${E(n,t.mae_w,1)} W`)}
            ${this._validatedRow(n,i(n,"dev.val.baseline"),E(n,t.baseline_nde,4)??e)}
            ${this._validatedRow(n,i(n,"dev.val.events"),t.n_events===null?e:String(t.n_events))}
            ${this._validatedRow(n,i(n,"dev.val.holdout"),O(t.holdout_start_ms,t.holdout_end_ms,this.tz,n)??e)}
            ${this._validatedRow(n,i(n,"dev.val.cutoff"),x(t.train_cutoff_ms,this.tz,n)??e)}
          `:d;return o`
      <section class="card">
        <div class="head">
          <h3 class="heading pg-heading">${i(n,"dev.val.heading")}</h3>
        </div>
        <dl class="grid">
          ${this._validatedRow(n,i(n,"dev.val.error"),this._pct(n,this.device.error_pct))}
          ${a}
        </dl>
        <p class="basis pg-label">${r}</p>
        ${this._excludedLine(n,t.excluded_n)}
      </section>
    `}focusName(){this.renderRoot.querySelector("h2.name")?.focus()}focusMergeOpen(){let n=this.renderRoot.querySelector('pg-button[data-action="merge-device"]');(n?.shadowRoot?.querySelector("button")??n)?.focus()}focusBackfillOpen(){let n=this.renderRoot.querySelector('pg-button[data-action="backfill"]');(n?.shadowRoot?.querySelector("button")??n)?.focus()}focusBackfillCard(){let e=this.renderRoot.querySelector("pg-backfill-card")?.shadowRoot?.querySelector("pg-button");(e?.shadowRoot?.querySelector("button")??e)?.focus()}focusVersionsHeading(){this.renderRoot.querySelector("pg-device-versions-card")?.focusHeading()}focusRenameOpen(){let n=this.renderRoot.querySelector('pg-button[data-action="rename-device"]');(n?.shadowRoot?.querySelector("button")??n)?.focus()}_evidenceEl(){return this.renderRoot.querySelector("pg-evidence")}_tracesEl(){return this.renderRoot.querySelector("pg-traces")}focusTile(n){this._tracesEl()?.focusTile(n)}focusTracesHeading(){this._tracesEl()?.focusHeading()}focusRun(n){this._evidenceEl()?.focusRun(n)}focusHeading(){this._evidenceEl()?.focusHeading()}focusRestore(n){this._evidenceEl()?.focusRestore(n)}focusDisclosure(){this._evidenceEl()?.focusDisclosure()}render(){if(!this.device)return d;let n=this.lang??"en";return o`
      <div class="cards">
        ${this._header(n)}
        ${this.proposal?o`<pg-proposal-card
              .lang=${n}
              .tz=${this.tz}
              .proposal=${this.proposal}
              .pending=${this.proposalPending}
              .error=${this.proposalError}
              .offline=${this.offline}
            ></pg-proposal-card>`:this.pendingMerge?o`<pg-merge-pending-card
                .lang=${n}
                .names=${this.pendingMerge.names}
                .disabled=${this.offline}
              ></pg-merge-pending-card>`:d}
        ${this.mergeUndo?o`<pg-merge-applied-card
              .lang=${n}
              .tz=${this.tz}
              .undo=${this.mergeUndo}
              .offline=${this.offline}
            ></pg-merge-applied-card>`:d}
        ${vt(this.backfill,this.backfillState)!=="none"?o`<pg-backfill-card
              .lang=${n}
              .tz=${this.tz}
              .block=${this.backfill}
              .state=${this.backfillState}
              .pending=${this.backfillPending}
              .offline=${this.offline}
            ></pg-backfill-card>`:d}
        ${this._validationCard(n)}
        <section class="card">
          <pg-drift .lang=${n} .tz=${this.tz} .drift=${this.drift}></pg-drift>
        </section>
        <pg-device-versions-card
          .lang=${n}
          .tz=${this.tz}
          .versions=${this.versions??[]}
          .activeV=${this.activeV}
          .disabled=${this.disabled}
          .offline=${this.offline}
        ></pg-device-versions-card>
        <section class="card">
          <pg-traces
            .lang=${n}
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
            .lang=${n}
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
    `}};customElements.get("pg-device-detail")||customElements.define("pg-device-detail",sr);var ar=class extends g{static{this.properties={lang:{type:String},row:{attribute:!1},selected:{type:Boolean}}}static{this.styles=[m,h`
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
    `]}_meta(n){if(ha(this.row)==="dev.row.error"){let t=E(n,this.row.error_pct,1)??i(n,"common.na");return i(n,"dev.row.error",{pct:t})}return i(n,"dev.row.no_figure")}_chips(n){let e=[o`<pg-chip .label=${i(n,$e(this.row))}></pg-chip>`];return this.row.merge_pending&&!this.row.update_available&&e.unshift(o`<pg-chip .label=${i(n,"chip.merge_pending")}></pg-chip>`),this.row.update_available&&e.unshift(o`<pg-chip
          emphasis
          .label=${i(n,"chip.update_available")}
        ></pg-chip>`),this.row.drift&&e.push(o`<pg-chip .label=${i(n,"dev.chip.drift")}></pg-chip>`),e.push(o`<pg-chip
        .label=${i(n,this.row.kind==="program"?"kind.program":"kind.switched")}
      ></pg-chip>`),e}_onClick(){this.dispatchEvent(new CustomEvent("pg-select",{detail:this.row.uuid,bubbles:!0,composed:!0}))}render(){if(!this.row)return d;let n=this.lang??"en";return o`
      <button
        class="row ${this.selected?"selected":""}"
        type="button"
        aria-current=${this.selected?"true":d}
        @click=${this._onClick}
      >
        <span class="name pg-heading"
          >${this.row.name??i(n,"candidate.unnamed")}</span
        >
        <span class="meta pg-label">${this._meta(n)}</span>
        <span class="chips">${this._chips(n)}</span>
      </button>
    `}};customElements.get("pg-device-row")||customElements.define("pg-device-row",ar);var or=class extends g{static{this.properties={lang:{type:String},rows:{attribute:!1},total:{type:Number},selected:{type:String}}}static{this.styles=[m,h`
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
    `]}focusRow(n){let t=Array.from(this.renderRoot.querySelectorAll("pg-device-row")).find(a=>a.row?.uuid===n);if(!t)return;(t.shadowRoot?.querySelector("button")??t).focus()}focusHeading(){this.renderRoot.querySelector(".heading")?.focus()}_onSelect(n){n.stopPropagation(),this.dispatchEvent(new CustomEvent("pg-select",{detail:n.detail,bubbles:!0,composed:!0}))}render(){let n=this.lang??"en",e=this.rows??[];return o`
      <h2 class="heading pg-heading" tabindex="-1">
        ${i(n,"dev.heading_count",{n:this.total??e.length})}
      </h2>
      <p class="note pg-label">${i(n,"dev.note")}</p>
      <ul class="rows" @pg-select=${this._onSelect}>
        ${e.map(t=>o`<li>
            <pg-device-row
              .lang=${n}
              .row=${t}
              .selected=${t.uuid===this.selected}
            ></pg-device-row>
          </li>`)}
      </ul>
    `}};customElements.get("pg-device-list")||customElements.define("pg-device-list",or);var I=h`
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

  .heading,
  .lead,
  .body,
  .note {
    margin: 0;
  }

  .lead,
  .body {
    margin-top: 8px;
  }

  .body,
  .lead {
    overflow-wrap: anywhere;
  }

  .note {
    margin-top: 4px;
    color: var(--pg-text-2);
  }

  /* The field groups: 24 px between groups, the legend 16 px above its first
     field row (S71). */
  .groups {
    display: flex;
    flex-direction: column;
    gap: 24px;
    margin-top: 16px;
  }

  fieldset {
    border: 0;
    margin: 0;
    padding: 0;
    /* A fieldset defaults to min-width: min-content, which makes it refuse to
       shrink below its widest child: with a 60-character option label the phases
       card's fieldset stayed 617 px wide inside a 256 px card and pushed the page
       into a horizontal scroll at 320 px (S71 "Selects": the control never widens
       the card; matrix 128/146). The explicit 0 lets the fieldset, and with it the
       selects, follow the card. */
    min-inline-size: 0;
  }

  legend {
    padding: 0;
    margin-bottom: 16px;
  }

  .fields {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  /* Locked fields during a write (S71): the fieldset is disabled, and these
     rules restore the idle look, so a fast save never flashes a greyed form. The
     action buttons stay aria-disabled and focusable, never disabled. */
  fieldset[disabled] input,
  fieldset[disabled] select,
  fieldset[disabled] textarea,
  fieldset[disabled] label {
    color: var(--pg-text);
    background: var(--pg-surface);
    border-color: var(--pg-control-border);
    opacity: 1;
    cursor: not-allowed;
  }

  /* The action row: 24 px below the last field, buttons 8 px apart and wrapping;
     below 600 each is full width and stacked, Save first. */
  .action {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin-top: 24px;
  }

  @container (max-width: 599px) {
    .action {
      flex-direction: column;
      align-items: stretch;
    }
  }

  /* The trailing slot: 16 px below the action row, at most one block. */
  .trailing {
    margin-top: 16px;
  }

  .trailing:empty {
    display: none;
  }

  /* A refusal without a field sits in a focusable alert wrapper (S71). */
  .refusal {
    outline: none;
  }

  /* The first-read placeholder: one static 160 px block under aria-busy. */
  .skeleton {
    height: 160px;
    border-radius: 4px;
    background: var(--pg-chip);
  }

  /* The card-level error / not loaded block (S70). */
  .state {
    padding: 48px 0;
    text-align: center;
  }

  .state-heading {
    margin: 0;
  }

  .state-body {
    max-width: 40em;
    margin: 8px auto 0;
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
`;var V=h`
  .field-row {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  input[type="text"],
  input[type="password"],
  select,
  input[type="time"],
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
    /* S71 "Selects": a long label clips inside the closed control by the user
       agent's own behaviour and is whole in the opened list, and the control
       NEVER widens the card. Without this cap a 60-character option (the phases
       and sessions lists) sizes the select to its longest option and pushes the
       card into a horizontal scroll at 320 px. */
    max-inline-size: 100%;
    min-inline-size: 0;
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
`,Ee=h`
  .check-row {
    position: relative;
    display: flex;
    align-items: center;
    gap: 8px;
    min-height: 44px;
    padding: 8px 12px;
    cursor: pointer;
  }

  .check-row input {
    position: absolute;
    inset-block-start: 0;
    inset-inline-start: 0;
    inline-size: 44px;
    block-size: 44px;
    margin: 0;
    opacity: 0;
    cursor: pointer;
  }

  .check-row input[aria-disabled="true"],
  .check-row input[aria-disabled="true"] ~ * {
    cursor: not-allowed;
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

  .check-row input:checked ~ .mark {
    border-color: var(--pg-accent);
    background: var(--pg-accent);
    box-shadow: inset 0 0 0 3px var(--pg-surface);
  }

  .check-row input:focus-visible ~ .mark {
    outline: 2px solid var(--pg-accent);
    outline-offset: 2px;
  }

  .check-label {
    min-width: 0;
    overflow-wrap: anywhere;
    color: var(--pg-text);
  }

  /* One check group: the row, then its description 8 px below (S76). */
  .check-group {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  /* The description wraps under its row, aligned with the label's row start. */
  .check-desc {
    margin: 0;
    padding-inline: 12px;
    color: var(--pg-text-2);
  }

  .check-desc.body-text {
    color: var(--pg-text);
  }

  @media (forced-colors: active) {
    .mark {
      forced-color-adjust: none;
      border-color: CanvasText;
      background: Canvas;
    }

    .check-row input:checked ~ .mark {
      background: Highlight;
      box-shadow: inset 0 0 0 4px Canvas;
    }
  }
`;function W(s,n){if(s==="conflict")return{kind:"stale",field:null,key:"settings.stale",params:{}};if(Ss.includes(s)){let e=`settings.refused.${s}`;return n!==null&&n!==""?{kind:"field",field:n,key:e,params:{}}:{kind:"banner",field:null,key:e,params:{}}}return{kind:"banner",field:null,key:"settings.refused.unknown",params:{code:s}}}var Zl={cost_limit_needs_prices:"month_cost_limit",max_tokens_above_run_cap:"max_tokens_per_call"};function bo(s,n,e){if(s==="value_out_of_range"){let r=n??"",a=r===""?null:e(r);if(a!==null)return{kind:"field",field:r,key:"settings.err.range",params:{min:a.min,max:a.max}}}let t=n!==null&&n!==""?n:Zl[s]??null;return W(s,t)}function wo(s,n){if(s==="value_out_of_range"){let e=n??"schedule_time";return{kind:"field",field:e,key:e==="schedule_time"?"settings.err.time":"settings.err.choice",params:{}}}return W(s,n)}function yo(s){return s==="conflict"?{kind:"stale",field:null,key:"settings.llm.job_conflict",params:{}}:W(s,null)}function Ct(s,n){return s!=="granted"?!1:n?.needs_consent===!0}function G(s,n){let e=new Set([...Object.keys(s),...Object.keys(n)]);for(let t of e)if(s[t]!==n[t])return!0;return!1}function Z(s,n){return G(s.draft,s.values)?{values:s.values,token:s.token,draft:s.draft,readOnly:n.readOnly}:{values:n.values,token:n.token,draft:n.values,readOnly:n.readOnly}}var Yl=3e3;function ko(s){let{read:n,isRunning:e,setTimeout:t,clearTimeout:r,visible:a,connected:l,onState:c}=s,u=null,p=0,f=!1;function _(){u!==null&&(r(u),u=null)}function y(){_(),!(f||!l()||!a())&&(u=t(()=>{k()},Yl))}async function k(){_();let R=p+=1,T;try{T=await n()}catch{R===p&&y();return}R===p&&(c(T),e(T)?y():_())}return{start(){if(f=!1,!l()||!a()){_();return}k()},stop(){f=!0,p+=1,_()},visibilityChanged(){if(!f){if(a()&&l()){u===null&&k();return}_()}}}}var ee="\0other";function Tt(s,n){let e=[{value:"",kind:"none"}];for(let t of s)e.push({value:t.id,kind:"listed",label:t.label});return n!==null&&n!==""&&!s.some(t=>t.id===n)&&e.push({value:n,kind:"not_in_list",id:n}),e.push({value:ee,kind:"other"}),e}function Dt(s,n){if(s===ee){let e=n.trim();return e===""?null:e}return s===""?null:s}function xo(s,n){if(n.error!==null)return{key:"settings.phases.check.error",params:{code:n.error}};if(n.result===null)return{key:"settings.phases.check.checking",params:{}};if(n.result==="ok"||n.result==="inverted"||n.result==="mismatch"){let e=i(s,"common.na");return{key:`settings.phases.check.${n.result}`,params:{phase:N(s,n.phase_w)??e,grid:N(s,n.grid_w)??e}}}return{key:"settings.phases.check.skipped",params:{}}}function $o(s){return s==="user"||s==="end_date"||s==="plug_metered"?`settings.sessions.reason.${s}`:"settings.sessions.reason.other"}var lr=[{key:"phase_l1",label:"settings.phases.l1"},{key:"phase_l2",label:"settings.phases.l2"},{key:"phase_l3",label:"settings.phases.l3"}],dr="invert_phases",cr="settings-phases-heading",ur=s=>`settings-phases-${s}`,Pt=s=>`settings-phases-${s}-text`,So={phase_l1:"",phase_l2:"",phase_l3:"",phase_l1_text:"",phase_l2_text:"",phase_l3_text:"",invert_phases:!1},pr=class extends g{constructor(){super(...arguments);this._loadState="loading";this._card={values:{...So},token:"",draft:{...So},readOnly:{}};this._choices=[];this._gridSensors=[];this._truncated=!1;this._pending=!1;this._refusal=null;this._check={result:null,phase_w:null,grid_w:null,error:null};this._checking=!1;this._checkSeq=0;this._onRetry=()=>{this._loadState="loading",this.requestUpdate(),this.refresh()};this._onCheckAgain=()=>{this._requestCheck()};this._onSave=async()=>{if(!(this._pending||this.offline===!0||this.hass===void 0||this._loadState!=="ready")){for(let e of lr)if(this._card.draft[e.key]===ee&&this._card.draft[`${e.key}_text`].trim()===""){this._refusal={kind:"field",field:e.key,key:"settings.err.entity_id",params:{}},this.requestUpdate(),this._focus(`#${Pt(e.key)}`);return}this._pending=!0,this._refusal=null,this.requestUpdate();try{let e=await Ts(this.hass,{l1:this._resolved("phase_l1"),l2:this._resolved("phase_l2"),l3:this._resolved("phase_l3"),invert:this._card.draft.invert_phases===!0},this._card.token);e.ok?(this._applyAnswer(e.state),this._toast("settings.toast.phases_saved"),this._saved()):this._showRefusal(e.refused.code,e.refused.field)}catch(e){this._showRefusal(w(e),null)}finally{this._pending=!1,this.requestUpdate()}}};this._onDiscard=()=>{this._card={...this._card,draft:{...this._card.values}},this._refusal=null,this.requestUpdate(),this._focus("#"+cr)};this._onReload=()=>{this._refusal=null,this.requestUpdate(),this.refresh({force:!0}).then(()=>{this._focus("#"+cr)})}}static{this.properties={hass:{attribute:!1},lang:{type:String},offline:{type:Boolean}}}static{this.styles=[m,I,V,Ee,h`
      .heading {
        scroll-margin-top: 16px;
      }

      .fields {
        margin-top: 16px;
      }

      .list-notes {
        margin-top: 8px;
      }

      .list-notes .field-hint {
        overflow-wrap: anywhere;
      }

      .invert-row {
        margin-top: 24px;
      }

      .check-notice {
        margin-top: 16px;
      }

      .clear-notice {
        margin-top: 16px;
      }

      .check-title {
        font-weight: 500;
      }

      .check-body {
        margin: 4px 0 0;
      }

      .check-action {
        margin-top: 8px;
      }

      .entity-input {
        margin-top: 8px;
      }

      .field-error-block {
        margin: 0;
        color: var(--pg-danger);
      }
    `]}connectedCallback(){super.connectedCallback(),this.refresh()}_lang(){return this.lang??"en"}_locked(){return this._pending===!0||this.offline===!0}_dirty(){return G(this._card.draft,this._card.values)}_savedMapping(){return this._card.values.phase_l1!==""||this._card.values.phase_l2!==""||this._card.values.phase_l3!==""}_draftEmpty(){return lr.every(e=>this._resolved(e.key)===null)}_resolved(e){return Dt(this._card.draft[e],this._card.draft[`${e}_text`])}_draftFrom(e){return{phase_l1:e.l1??"",phase_l2:e.l2??"",phase_l3:e.l3??"",phase_l1_text:"",phase_l2_text:"",phase_l3_text:"",invert_phases:e.invert===!0}}async refresh(e={}){if(this.hass!==void 0){try{let t=await Cs(this.hass);if(!t.ok){this._fail(t.refused.code),this.requestUpdate();return}this._choices=t.state.choices??[],this._gridSensors=t.state.grid_device_sensors??[],this._truncated=t.state.truncated===!0;let r=this._draftFrom(t.state),a={values:r,token:t.state.expect,readOnly:{}};this._card=e.force===!0?{values:r,token:a.token,draft:{...r},readOnly:{}}:Z(this._card,a),this._loadState="ready",!this._dirty()&&this._savedMapping()&&this._requestCheck()}catch(t){this._fail(w(t))}this.requestUpdate()}}_fail(e){this._loadState!=="ready"&&(this._loadState=e==="not_loaded"?"not_loaded":"error")}_onSelect(e,t){let r=t.target.value;this._card={...this._card,draft:{...this._card.draft,[e]:r}},this._refusal?.kind==="field"&&this._refusal.field===e&&(this._refusal=null),this.requestUpdate(),this._requestCheck()}_onTextInput(e,t){let r=t.target.value;this._card={...this._card,draft:{...this._card.draft,[`${e}_text`]:r}},this._refusal?.kind==="field"&&this._refusal.field===e&&(this._refusal=null),this.requestUpdate()}_onInvert(e){let t=e.target.checked;this._card={...this._card,draft:{...this._card.draft,invert_phases:t}},this._refusal?.kind==="field"&&this._refusal.field===dr&&(this._refusal=null),this.requestUpdate()}_requestCheck(){if(this.hass===void 0)return;let e=this._checkSeq+=1;this._checking=!0,this._check={...this._check,error:null},this.requestUpdate(),Ds(this.hass,{l1:this._resolved("phase_l1"),l2:this._resolved("phase_l2"),l3:this._resolved("phase_l3")}).then(t=>{e===this._checkSeq&&(t.ok?this._check=this._checkFrom(t.state):this._check={result:null,phase_w:null,grid_w:null,error:t.refused.code})}).catch(t=>{e===this._checkSeq&&(this._check={result:null,phase_w:null,grid_w:null,error:w(t)})}).finally(()=>{e===this._checkSeq&&(this._checking=!1,this.requestUpdate())})}_checkFrom(e){return{result:e.result,phase_w:e.phase_w,grid_w:e.grid_w,error:null}}_applyAnswer(e){this._choices=e.choices??this._choices,this._truncated=e.truncated===!0;let t=this._draftFrom(e);this._card={values:t,token:e.expect,draft:{...t},readOnly:{}}}_showRefusal(e,t){let r=W(e,t);if(this._refusal=r,this.requestUpdate(),r.kind==="field"&&r.field!==null){let l=this._card.draft[r.field]===ee?`#${Pt(r.field)}`:`#${ur(r.field)}`;this._focus(l);return}if(r.kind==="stale"){this._focusStaleAction();return}r.kind==="banner"&&this._focus(".refusal")}async _focusStaleAction(){await this.updateComplete;let e=this.renderRoot.querySelector(".stale pg-banner");(e?.shadowRoot?.querySelector("button.action")??e)?.focus()}async _focus(e){await this.updateComplete,this.renderRoot.querySelector(e)?.focus()}_toast(e,t){this.dispatchEvent(new CustomEvent("pg-settings-toast",{detail:{key:e,params:t},bubbles:!0,composed:!0}))}_saved(){this.dispatchEvent(new CustomEvent("pg-settings-saved",{detail:{section:"phases"},bubbles:!0,composed:!0}))}_optionLabel(e,t){return t.kind==="none"?i(e,"settings.phases.none"):t.kind==="listed"?t.label??t.value:t.kind==="not_in_list"?i(e,"settings.phases.not_in_list",{id:t.id??t.value}):i(e,"settings.choices.other")}_optionsFor(e){return Tt(this._choices,this._card.values[e.key])}_fieldError(e){return this._refusal?.kind==="field"&&this._refusal.field===e}_renderField(e,t){let r=this._card.draft[t.key],a=this._refusal,l=a?.kind==="field"&&a.field===t.key,c=l&&a!==null?i(e,a.key,a.params):null;return o`<div class="field-row">
      <label class="pg-label" for=${ur(t.key)}>${i(e,t.label)}</label>
      <select
        id=${ur(t.key)}
        data-field=${t.key}
        aria-invalid=${l?"true":d}
        @change=${u=>this._onSelect(t.key,u)}
      >
        ${this._optionsFor(t).map(u=>o`<option value=${u.value} ?selected=${u.value===r}>
            ${this._optionLabel(e,u)}
          </option>`)}
      </select>
      ${r===ee?o`<div class="field-row entity-input">
            <label class="pg-label" for=${Pt(t.key)}>${i(e,"settings.choices.entity_id")}</label>
            <input
              type="text"
              id=${Pt(t.key)}
              data-field=${t.key}
              autocomplete="off"
              autocapitalize="off"
              spellcheck="false"
              aria-invalid=${l?"true":d}
              .value=${this._card.draft[`${t.key}_text`]}
              @input=${u=>this._onTextInput(t.key,u)}
              @change=${()=>this._requestCheck()}
            />
            <p class="field-hint pg-label">${i(e,"settings.choices.entity_id.hint")}</p>
          </div>`:d}
      ${c!==null?o`<p class="field-error-block pg-label">${c}</p>`:d}
    </div>`}_renderCheckNotice(e){let t=this._draftEmpty()?{result:"skipped",phase_w:null,grid_w:null,error:null}:{result:this._checking?null:this._check.result,phase_w:this._check.phase_w,grid_w:this._check.grid_w,error:this._checking?null:this._check.error},r=xo(e,t);return o`<pg-notice class="check-notice">
      <div class="check-title pg-body">${i(e,"settings.phases.check.title")}</div>
      <p class="check-body pg-body">${i(e,r.key,r.params)}</p>
      <div class="check-action">
        <pg-button
          variant="text"
          .label=${i(e,"settings.phases.check.again")}
          @click=${this._onCheckAgain}
        ></pg-button>
      </div>
    </pg-notice>`}_renderTrailing(e){let t=this._refusal;return t===null||t.kind==="field"?d:t.kind==="stale"?o`<div class="stale">
        <pg-banner
          variant="danger"
          .text=${i(e,t.key,t.params)}
          .actionLabel=${i(e,"settings.stale.action")}
          @pg-action=${this._onReload}
        ></pg-banner>
      </div>`:o`<div class="refusal" tabindex="-1" role="alert">
      <pg-banner variant="danger" .text=${i(e,t.key,t.params)}></pg-banner>
    </div>`}_renderLoading(e){return o`<section class="card" aria-busy="true">
      <span class="visually-hidden">${i(e,"common.loading")}</span>
      <div class="skeleton" aria-hidden="true"></div>
    </section>`}_renderNotLoaded(e){return o`<section class="card state" tabindex="-1">
      <p class="state-body pg-body">${i(e,"error.not_loaded")}</p>
    </section>`}_renderError(e){return o`<section class="card state" tabindex="-1">
      <h3 class="state-heading pg-heading">${i(e,"settings.error.heading")}</h3>
      <p class="state-body pg-body">${i(e,"error.load_body")}</p>
      <pg-button variant="text" .label=${i(e,"error.retry")} @click=${this._onRetry}></pg-button>
    </section>`}render(){let e=this._lang();if(this._loadState==="loading")return this._renderLoading(e);if(this._loadState==="not_loaded")return this._renderNotLoaded(e);if(this._loadState==="error")return this._renderError(e);let t=this._fieldError(dr);return o`<section
      class="card"
      aria-busy=${this._pending===!0?"true":d}
    >
      <h3 class="heading pg-heading" id=${cr} tabindex="-1">
        ${i(e,"settings.phases.heading")}
      </h3>
      <p class="lead pg-body">${i(e,"settings.phases.lead")}</p>
      <fieldset ?disabled=${this._pending===!0}>
        <div class="fields">
          ${lr.map(r=>this._renderField(e,r))}
          <div class="list-notes">
            <p class="field-hint pg-label">${i(e,"settings.phases.list_hint")}</p>
            ${this._truncated?o`<p class="field-hint pg-label">${i(e,"settings.choices.truncated")}</p>`:d}
            <p class="field-hint pg-label">${this._gridSensors.length===0?i(e,"settings.phases.grid_sensors_none"):i(e,"settings.phases.grid_sensors",{sensors:this._gridSensors.map(r=>r.label).join(", ")})}</p>
          </div>
        </div>
        <div class="check-group invert-row">
          <label class="check-row">
            <input
              type="checkbox"
              data-field=${dr}
              .checked=${this._card.draft.invert_phases===!0}
              aria-invalid=${t?"true":d}
              @change=${this._onInvert}
            />
            <span class="mark" aria-hidden="true"></span>
            <span class="check-label pg-body">${i(e,"settings.phases.invert")}</span>
          </label>
          <p class="check-desc pg-label">${i(e,"settings.phases.invert.desc")}</p>
        </div>
        ${this._draftEmpty()&&this._savedMapping()?o`<pg-notice class="clear-notice" .label=${i(e,"settings.phases.clear_notice")}></pg-notice>`:d}
        ${this._renderCheckNotice(e)}
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending===!0?i(e,"settings.save.pending"):i(e,"settings.phases.cta")}
          .disabled=${this._locked()}
          @click=${this._onSave}
        ></pg-button>
        ${this._dirty()&&this._loadState==="ready"?o`<pg-button
              variant="text"
              .label=${i(e,"settings.discard")}
              .disabled=${this._locked()}
              @click=${this._onDiscard}
            ></pg-button>`:d}
      </div>
      <div class="trailing">${this._renderTrailing(e)}</div>
    </section>`}};customElements.get("pg-settings-phases-card")||customElements.define("pg-settings-phases-card",pr);function hr(s,n,e="button"){let t=s.querySelector(n);if(t===null)return null;let a=t.shadowRoot?.querySelector(e)??t;return a.focus(),a}function At(s){let n=null;return{request(e){n=s.loading()?e:null,s.run(e)},settled(){if(n===null||s.loading())return;let e=n;n=null,s.run(e)},drop(){n=null}}}var Jl=".state, .skeleton";async function zt(s){let n=s.querySelector(Jl);if(n===null)return null;n.scrollIntoView({block:"start"});let e=n.querySelector("pg-button");return e===null?(n.focus(),n):(await e.updateComplete,hr(n,"pg-button"))}var Eo={plug:"",plug_text:"",target:"",end:""},Ro="settings-sessions-heading",Mt="settings-sessions-plug",gr="settings-sessions-plug-text",mr="settings-sessions-target",fr="settings-sessions-end",vr=class extends g{constructor(){super(...arguments);this._loadState="loading";this._state=null;this._draft={...Eo};this._pending=!1;this._ending=null;this._refusal=null;this._onRetry=()=>{this._loadState="loading",this.requestUpdate(),this.refresh()};this._onStart=async()=>{if(this._pending||this.offline===!0||this.hass===void 0||this._loadState!=="ready"||!this._canStart())return;let e=this._plugValue();if(e!==null){this._pending=!0,this._refusal=null,this.requestUpdate();try{let t=await As(this.hass,{plug:e,target:this._draft.target,end:this._draft.end===""?null:this._draft.end});t.ok?(this._state=t.state,this._draft={...Eo},this._toast("settings.toast.session_started")):this._showRefusal(t.refused.code,t.refused.field)}catch(t){this._showRefusal(w(t),null)}finally{this._pending=!1,this.requestUpdate()}}};this._onEnd=async e=>{if(!(this._ending!==null||this.offline===!0||this.hass===void 0||this._loadState!=="ready")){this._ending=e,this._refusal=null,this.requestUpdate();try{let t=await zs(this.hass,e);if(t.ok){this._state=t.state,this._toast("settings.toast.session_ended");let r=this._state.active.length>0?".row[data-session] pg-button":`#${Mt}`;this._focus(r)}else t.refused.code==="target_gone"?(await this.refresh(),this._refusal={kind:"banner",field:null,key:"settings.sessions.end_gone",params:{}},this._focus(".refusal")):this._showRefusal(t.refused.code,t.refused.field)}catch(t){this._showRefusal(w(t),null)}finally{this._ending=null,this.requestUpdate()}}};this._onReload=()=>{this._refusal=null,this.requestUpdate(),this.refresh().then(()=>{this._focus("#"+Ro)})}}static{this.properties={hass:{attribute:!1},lang:{type:String},tz:{type:String},offline:{type:Boolean}}}static{this.styles=[m,I,V,h`
      .heading {
        scroll-margin-top: 16px;
      }

      .block {
        margin-top: 24px;
      }

      .subheading {
        margin: 0;
        font-weight: 500;
      }

      .rows {
        margin-top: 8px;
      }

      .row {
        display: flex;
        align-items: center;
        gap: 16px;
        min-height: 44px;
        padding-block: 8px;
        border-bottom: 1px solid var(--pg-divider);
      }

      .row-text {
        min-width: 0;
        flex: 1 1 auto;
      }

      .row-title {
        margin: 0;
        font-weight: 500;
        /* A plug or target label is server-derived text: it wraps anywhere and
           never widens the row (S78 E7 long-text, the S61 binding rule). */
        overflow-wrap: anywhere;
      }

      .row-meta {
        margin: 4px 0 0;
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }

      /* Below 560 the row's action drops under the text, full width (S78
         "Long text / German": "below 560 the row buttons drop under the text
         full width", the S58 list pattern). The column's stretch cross-axis makes
         the pg-button host full width, whose inner control is 100 %. */
      @container (max-width: 559px) {
        .row {
          flex-direction: column;
          align-items: stretch;
        }
      }

      .empty {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .fields {
        margin-top: 16px;
      }

      .list-notes {
        margin-top: 8px;
      }

      .entity-input {
        margin-top: 8px;
      }

      .field-error-block {
        margin: 0;
        color: var(--pg-danger);
      }
    `]}connectedCallback(){super.connectedCallback(),this.refresh()}_lang(){return this.lang??"en"}_locked(){return this._pending===!0||this.offline===!0}_plugValue(){return Dt(this._draft.plug,this._draft.plug_text)}_canStart(){return this._plugValue()!==null&&this._draft.target!==""}async refresh(){if(this.hass!==void 0){try{let e=await Ps(this.hass);if(!e.ok){this._fail(e.refused.code),this.requestUpdate();return}this._state=e.state,this._loadState="ready"}catch(e){this._fail(w(e))}this.requestUpdate()}}_fail(e){this._loadState!=="ready"&&(this._loadState=e==="not_loaded"?"not_loaded":"error")}_onPlugSelect(e){let t=e.target.value;this._draft={...this._draft,plug:t},this._refusal?.kind==="field"&&this._refusal.field==="plug"&&(this._refusal=null),this.requestUpdate()}_onPlugText(e){let t=e.target.value;this._draft={...this._draft,plug_text:t},this._refusal?.kind==="field"&&this._refusal.field==="plug"&&(this._refusal=null),this.requestUpdate()}_onTarget(e){let t=e.target.value;this._draft={...this._draft,target:t},this._refusal?.kind==="field"&&this._refusal.field==="target"&&(this._refusal=null),this.requestUpdate()}_onEndInput(e){let t=e.target.value;this._draft={...this._draft,end:t},this._refusal?.kind==="field"&&this._refusal.field==="end"&&(this._refusal=null),this.requestUpdate()}_showRefusal(e,t){let r=W(e,t);if(this._refusal=r,this.requestUpdate(),r.kind==="field"&&r.field!==null){let a=r.field==="plug"&&this._draft.plug===ee?`#${gr}`:r.field==="plug"?`#${Mt}`:r.field==="target"?`#${mr}`:`#${fr}`;this._focus(a);return}r.kind==="banner"&&this._focus(".refusal")}async _focus(e){return await this.updateComplete,hr(this.renderRoot,e)}_toast(e,t){this.dispatchEvent(new CustomEvent("pg-settings-toast",{detail:{key:e,params:t},bubbles:!0,composed:!0}))}_when(e){return x(e,this.tz,this._lang())??i(this._lang(),"common.na")}_plugOptions(){return Tt(this._state?.plugs??[],null)}_plugOptionLabel(e,t){return t.kind==="none"?i(e,"settings.sessions.pick"):t.kind==="listed"?t.label??t.value:i(e,"settings.choices.other")}_targetOptions(){let e=this._state?.targets??[];return{candidates:e.filter(t=>t.kind==="candidate"),devices:e.filter(t=>t.kind==="device")}}_fieldError(e){return this._refusal?.kind==="field"&&this._refusal.field===e}_renderRefusalText(e){let t=this._refusal;return t===null||t.kind!=="field"||t.field===null?null:i(e,t.key,t.params)}_renderRunning(e){let t=this._state?.active??[];return o`<section class="block">
      <h4 class="subheading pg-body">${i(e,"settings.sessions.active.heading")}</h4>
      ${t.length===0?o`<p class="empty pg-body">${i(e,"settings.sessions.active.empty")}</p>`:o`<div class="rows">
            ${t.map(r=>o`<div class="row" data-session=${r.id}>
                <div class="row-text">
                  <p class="row-title pg-body">
                    ${r.target_label??i(e,"settings.sessions.target_gone")}
                  </p>
                  <p class="row-meta pg-label">
                    ${r.plug_label??""} ·
                    ${i(e,"settings.sessions.started",{when:this._when(r.started_ms)})}${r.planned_end_ms!==null?o` · ${i(e,"settings.sessions.ends",{when:this._when(r.planned_end_ms)})}`:d}
                  </p>
                </div>
                <pg-button
                  variant="outlined"
                  .label=${this._ending===r.id?i(e,"settings.sessions.end.pending"):i(e,"settings.sessions.end")}
                  .ariaLabel=${i(e,"settings.sessions.end_aria",{target:r.target_label??i(e,"settings.sessions.target_gone")})}
                  .disabled=${this._ending!==null||this.offline===!0}
                  @click=${()=>this._onEnd(r.id)}
                ></pg-button>
              </div>`)}
          </div>`}
    </section>`}_renderHistory(e){let t=this._state?.history??[];return o`<section class="block">
      <h4 class="subheading pg-body">${i(e,"settings.sessions.history.heading")}</h4>
      ${t.length===0?o`<p class="empty pg-body">${i(e,"settings.sessions.history.empty")}</p>`:o`<div class="rows">
            ${t.map(r=>o`<div class="row" data-history=${r.id}>
                <div class="row-text">
                  <p class="row-title pg-body">
                    ${r.target_label??i(e,"settings.sessions.target_gone")}
                  </p>
                  <p class="row-meta pg-label">
                    ${r.plug_label??""} ·
                    ${i(e,"settings.sessions.range",{start:this._when(r.started_ms),end:this._when(r.ended_ms)})} ·
                    ${i(e,$o(r.end_reason))}
                  </p>
                </div>
              </div>`)}
            ${this._state?.history_truncated?o`<p class="field-hint pg-label">${i(e,"settings.sessions.truncated")}</p>`:d}
          </div>`}
    </section>`}_renderStart(e){let t=this._targetOptions(),r=this._draft.plug,a=this._fieldError("plug"),l=a?this._renderRefusalText(e):null,c=this._fieldError("target"),u=this._fieldError("end");return o`<section class="block">
      <h4 class="subheading pg-body">${i(e,"settings.sessions.start.heading")}</h4>
      <fieldset ?disabled=${this._pending===!0}>
        <div class="fields">
          <div class="field-row">
            <label class="pg-label" for=${Mt}>${i(e,"settings.sessions.plug")}</label>
            <select
              id=${Mt}
              data-field="plug"
              aria-invalid=${a?"true":d}
              @change=${this._onPlugSelect}
            >
              ${this._plugOptions().map(p=>o`<option
                  value=${p.value}
                  ?disabled=${p.kind==="none"}
                  ?selected=${p.value===r}
                >
                  ${this._plugOptionLabel(e,p)}
                </option>`)}
            </select>
            <div class="list-notes">
              ${this._state?.plugs_truncated?o`<p class="field-hint pg-label">${i(e,"settings.choices.truncated")}</p>`:d}
            </div>
            ${r===ee?o`<div class="field-row entity-input">
                  <label class="pg-label" for=${gr}>${i(e,"settings.choices.entity_id")}</label>
                  <input
                    type="text"
                    id=${gr}
                    data-field="plug"
                    autocomplete="off"
                    autocapitalize="off"
                    spellcheck="false"
                    aria-invalid=${a?"true":d}
                    .value=${this._draft.plug_text}
                    @input=${this._onPlugText}
                  />
                  <p class="field-hint pg-label">${i(e,"settings.choices.entity_id.hint")}</p>
                </div>`:d}
            ${l!==null?o`<p class="field-error-block pg-label">${l}</p>`:d}
          </div>

          <div class="field-row">
            <label class="pg-label" for=${mr}>${i(e,"settings.sessions.target")}</label>
            <select
              id=${mr}
              data-field="target"
              aria-invalid=${c?"true":d}
              @change=${this._onTarget}
            >
              <option value="" disabled ?selected=${this._draft.target===""}>
                ${i(e,"settings.sessions.pick")}
              </option>
              <optgroup label=${i(e,"settings.sessions.group.candidates")}>
                ${t.candidates.map(p=>o`<option
                    value=${p.value}
                    ?selected=${p.value===this._draft.target}
                  >
                    ${p.label??p.value}
                  </option>`)}
              </optgroup>
              <optgroup label=${i(e,"settings.sessions.group.devices")}>
                ${t.devices.map(p=>o`<option
                    value=${p.value}
                    ?selected=${p.value===this._draft.target}
                  >
                    ${p.label??p.value}
                  </option>`)}
              </optgroup>
            </select>
            ${c?o`<p class="field-error-block pg-label">${this._renderRefusalText(e)}</p>`:d}
          </div>

          <div class="field-row">
            <label class="pg-label" for=${fr}>${i(e,"settings.sessions.end_at")}</label>
            <input
              type="datetime-local"
              id=${fr}
              data-field="end"
              autocomplete="off"
              aria-invalid=${u?"true":d}
              .value=${this._draft.end}
              @input=${this._onEndInput}
            />
            <p class="field-hint pg-label">
              ${i(e,"settings.sessions.end.hint",{tz:this.tz})}
            </p>
            ${u?o`<p class="field-error-block pg-label">${this._renderRefusalText(e)}</p>`:d}
          </div>
        </div>
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending===!0?i(e,"settings.sessions.cta.pending"):i(e,"settings.sessions.cta")}
          .description=${this._canStart()?"":i(e,"settings.sessions.reason_pick")}
          .disabled=${this._locked()||!this._canStart()}
          @click=${this._onStart}
        ></pg-button>
      </div>
    </section>`}_renderTrailing(e){let t=this._refusal;return t===null||t.kind==="field"?d:o`<div class="refusal" tabindex="-1" role="alert">
      <pg-banner variant="danger" .text=${i(e,t.key,t.params)}></pg-banner>
    </div>`}_renderLoading(e){return o`<section class="card" aria-busy="true">
      <span class="visually-hidden">${i(e,"common.loading")}</span>
      <div class="skeleton" aria-hidden="true"></div>
    </section>`}_renderNotLoaded(e){return o`<section class="card state" tabindex="-1">
      <p class="state-body pg-body">${i(e,"error.not_loaded")}</p>
    </section>`}_renderError(e){return o`<section class="card state" tabindex="-1">
      <h3 class="state-heading pg-heading">${i(e,"settings.error.heading")}</h3>
      <p class="state-body pg-body">${i(e,"error.load_body")}</p>
      <pg-button variant="text" .label=${i(e,"error.retry")} @click=${this._onRetry}></pg-button>
    </section>`}render(){let e=this._lang();return this._loadState==="loading"?this._renderLoading(e):this._loadState==="not_loaded"?this._renderNotLoaded(e):this._loadState==="error"?this._renderError(e):o`<section class="card" aria-busy=${this._pending===!0?"true":d}>
      <h3 class="heading pg-heading" id=${Ro} tabindex="-1">
        ${i(e,"settings.sessions.heading")}
      </h3>
      <p class="lead pg-body">${i(e,"settings.sessions.lead")}</p>
      ${this._renderRunning(e)} ${this._renderStart(e)} ${this._renderHistory(e)}
      <div class="trailing">${this._renderTrailing(e)}</div>
    </section>`}};customElements.get("pg-settings-sessions-card")||customElements.define("pg-settings-sessions-card",vr);var Xl=["max_device_error_pct","min_events_pass","min_events_figure","min_usable_days","min_covered_holdout_days","class_min_passing","class_max_median_pct","class_max_peer_pct"],_r=class extends g{constructor(){super(...arguments);this._expanded=!1}static{this.properties={lang:{type:String},tz:{type:String},report:{attribute:!1},loading:{type:Boolean},error:{type:String},_expanded:{state:!0}}}static{this.styles=[m,h`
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
    `]}_onToggle(){this._expanded=!this._expanded}_onRetry(){this.dispatchEvent(new CustomEvent("pg-report-retry",{bubbles:!0,composed:!0}))}willUpdate(e){e.has("report")&&(this._expanded=!1)}_na(e){return i(e,"common.na")}_pct(e,t){let r=E(e,t,1);return r===null?this._na(e):`${r} %`}focusHeading(){this.renderRoot.querySelector("h3")?.focus()}_body(e,t){return t.state==="none"?o`<p class="body pg-body">${i(e,"report.none")}</p>`:t.state==="refused"?o`<p class="body pg-body">
        ${i(e,"report.refused",{reason:wt(e,t.reason,t.thresholds)})}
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
    `}_classRow(e,t){let r=this._na(e);return o`<div class="rrow pg-body" role="row">
      <span class="cell first" role="cell">${t.class||r}</span>
      <span class="cell" role="cell">${t.peers??r}</span>
      <span class="cell" role="cell">${t.passing??r}</span>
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
        ${t.classes.map(r=>this._classRow(e,r))}
      </div>
    `}_sessionReason(e,t){let a=["insufficient_data","model_error"].includes(t)?`report.session_reason.${t}`:"report.session_reason.unknown";return i(e,a,{code:t})}_sessionRow(e,t){let r=this._na(e),a=t.passes?i(e,"report.result.pass"):t.reason?this._sessionReason(e,t.reason):i(e,"report.result.fail");return o`<div class="sess-row pg-body" role="row">
      <span class="cell first" role="cell">${t.name??r}</span>
      <span class="cell" role="cell"
        >${O(t.window_start_ms,t.window_end_ms,this.tz,e)??r}</span
      >
      <span class="cell" role="cell">${this._pct(e,t.error_pct)}</span>
      <span class="cell" role="cell">${a}</span>
    </div>`}_sessions(e,t){return t.sessions.length===0?o`<p class="none pg-body">${i(e,"report.sessions_none")}</p>`:o`
      <div class="table" role="table">
        <div class="sess-head rhead pg-term" role="row">
          <span class="cell" role="columnheader">${i(e,"report.col.device")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.window")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.error")}</span>
          <span class="cell" role="columnheader">${i(e,"report.col.result")}</span>
        </div>
        ${t.sessions.map(r=>this._sessionRow(e,r))}
      </div>
    `}_thresholds(e,t){let r=this._na(e),a=t.thresholds??{};return o`<dl class="pairs">
      ${Xl.map(l=>{let c=a[l],u=c==null?r:l.includes("_pct")?this._pct(e,c):`${c}`;return o`<div>
          <dt class="pg-term">${i(e,`report.th.${l}`)}</dt>
          <dd class="pg-body">${u}</dd>
        </div>`})}
    </dl>`}_details(e,t){let r=this._na(e);return t.state==="refused"?o`
        <div class="details">
          <section>
            <h4 class="pg-heading">${i(e,"report.thresholds")}</h4>
            ${this._thresholds(e,t)}
          </section>
          ${t.holdout?o`<section>
                <h4 class="pg-heading">${i(e,"report.holdout")}</h4>
                <p class="pg-body">
                  ${O(t.holdout.start_ms,t.holdout.end_ms,this.tz,e)??r}
                </p>
              </section>`:d}
          ${t.train_cutoff_ms!==null?o`<section>
                <h4 class="pg-heading">${i(e,"report.cutoff")}</h4>
                <p class="pg-body">
                  ${x(t.train_cutoff_ms,this.tz,e)??r}
                </p>
              </section>`:d}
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
            ${t.holdout?O(t.holdout.start_ms,t.holdout.end_ms,this.tz,e):r}
          </p>
        </section>
        <section>
          <h4 class="pg-heading">${i(e,"report.cutoff")}</h4>
          <p class="pg-body">
            ${t.train_cutoff_ms!==null?x(t.train_cutoff_ms,this.tz,e)??r:r}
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
      `;else if(this.report!==null){let r=this.report,a=ma(r.state);t=o`
        <div class="chip-row">
          <pg-chip .label=${i(e,Ze(r.state))}></pg-chip>
        </div>
        ${r.generated_ms!==null?o`<p class="run-at pg-label">
              ${i(e,"report.run_at",{when:x(r.generated_ms,this.tz,e)??this._na(e)})}
            </p>`:d}
        ${this._body(e,r)}
        ${r.excluded_total>=1?o`<p class="excluded pg-label">
              ${L(e,"val.excluded",r.excluded_total)}
            </p>`:d}
        ${a?o`<button
              class="toggle"
              type="button"
              aria-expanded=${this._expanded?"true":"false"}
              aria-controls="report-details"
              @click=${this._onToggle}
            >
              ${i(e,this._expanded?"report.hide":"report.show")}
            </button>`:d}
        ${a&&this._expanded?o`<div id="report-details" aria-busy=${this.loading?"true":d}>
              ${this._details(e,r)}
            </div>`:d}
      `}else t=o`<p class="body pg-body">${i(e,"report.none")}</p>`;return o`
      <section class="card" aria-busy=${this.loading?"true":d}>
        <h3 class="heading pg-heading" tabindex="-1">${i(e,"report.heading")}</h3>
        ${t}
      </section>
    `}};customElements.get("pg-validation-report")||customElements.define("pg-validation-report",_r);var br=class extends g{constructor(){super(...arguments);this._onReportRetry=e=>{e.stopPropagation(),this.dispatchEvent(new CustomEvent("pg-report-retry",{bubbles:!0,composed:!0}))};this._onSettingsSaved=()=>{this._refreshSettingsCards()}}static{this.properties={hass:{attribute:!1},lang:{type:String},tz:{type:String},wide:{type:Boolean},rows:{attribute:!1},loading:{type:Boolean},error:{type:String},selected:{type:String},detail:{attribute:!1},detailLoading:{type:Boolean},detailError:{type:String},report:{attribute:!1},reportLoading:{type:Boolean},reportError:{type:String},compare:{attribute:!1},checking:{type:Boolean},disabled:{type:Boolean},proposalPending:{type:String},proposalError:{type:String},offline:{type:Boolean},mergeUndo:{attribute:!1},backfillState:{attribute:!1},backfillPending:{attribute:!1},pendingStart:{type:Number},pendingRestoreId:{type:String}}}static{this.styles=[m,h`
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

      /* The Settings area (S77, S70): 32 px below the block above it, whose own
         16 px gap puts the h2 16 px above the first card. UI-SPEC "Layout and
         Placement" and matrix 127 pin the 32 px for BOTH tabs; the Training tab
         gets it from the page gap, this tab from this margin. */
      .settings-area {
        display: flex;
        flex-direction: column;
        gap: 16px;
        margin-top: 32px;
      }

      .settings-heading {
        margin: 0;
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
    `]}_onRetry(){this.dispatchEvent(new CustomEvent("pg-retry",{bubbles:!0,composed:!0}))}_onCheck(){this.dispatchEvent(new CustomEvent("pg-check",{bubbles:!0,composed:!0}))}focusReportHeading(){this.updateComplete.then(async()=>{let e=this.renderRoot.querySelector("pg-validation-report");e!==null&&(await e.updateComplete,e.focusHeading())})}refresh(){this._refreshSettingsCards()}_refreshSettingsCards(){this.renderRoot.querySelectorAll("pg-settings-phases-card, pg-settings-sessions-card").forEach(e=>{e.refresh()})}_renderList(e,t){return o`<div class="list-pane" aria-busy=${t.busy?"true":d}>
      ${t.busy?o`<span class="visually-hidden">${i(e,"common.loading")}</span>`:d}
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
        .versions=${this.detail.versions??[]}
        .activeV=${this.detail.active_v}
        .nameExpect=${this.detail.name_expect??null}
        .backfill=${this.detail.backfill??{record:null,running:!1}}
        .backfillState=${this.backfillState}
        .backfillPending=${this.backfillPending}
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
      `:o`<p class="pg-body">${i(e,"dev.detail_empty")}</p>`}_renderPopulated(e,t){let r=this.compare!==null?this._renderCompare(e):this._renderDetail(e);return this.wide?o`
        ${this._renderList(e,t)}
        <section class="detail-pane">${r}</section>
      `:this.compare!==null||this.selected!==null?o`<section class="detail-pane">${r}</section>`:this._renderList(e,t)}_renderCompare(e){let t=this.compare;return t===null?d:o`<pg-compare
      .lang=${e}
      .tz=${this.tz}
      .a=${t.a}
      .b=${t.b}
      .diff=${t.diff}
      .stepComparable=${t.stepComparable}
      .loading=${t.loading}
      .error=${t.error}
      .disabled=${this.disabled}
    ></pg-compare>`}_renderSettingsArea(e){return o`<section class="settings-area">
      <h2 class="settings-heading pg-display">${i(e,"settings.heading")}</h2>
      <pg-settings-phases-card
        .hass=${this.hass}
        .lang=${e}
        .offline=${this.offline===!0}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-phases-card>
      <pg-settings-sessions-card
        .hass=${this.hass}
        .lang=${e}
        .tz=${this.tz}
        .offline=${this.offline===!0}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-sessions-card>
    </section>`}render(){let e=this.lang??"en",t=yt({rows:this.rows,loading:this.loading,error:this.error}),r;switch(t.kind){case"loading":r=this._renderLoading(e);break;case"error":r=this._renderError(e);break;case"not_loaded":r=this._renderNotLoaded(e);break;case"forbidden":r=this._renderForbidden(e);break;case"empty":r=this._renderEmpty(e);break;default:r=this._renderPopulated(e,t);break}let a=t.kind!=="forbidden"&&t.kind!=="not_loaded"&&(this.wide||this.selected===null&&this.compare===null);return o`
      <pg-validation-report
        .lang=${e}
        .tz=${this.tz}
        .report=${this.report}
        .loading=${this.reportLoading}
        .error=${this.reportError}
        @pg-report-retry=${this._onReportRetry}
      ></pg-validation-report>
      <div class="tab-body ${t.kind==="populated"&&this.wide?"two-pane":""}">
        ${r}
      </div>
      ${a?this._renderSettingsArea(e):d}
    `}};customElements.get("pg-devices-tab")||customElements.define("pg-devices-tab",br);var wr=class extends g{static{this.properties={lang:{type:String},targets:{attribute:!1},loading:{type:Boolean},error:{type:String},target:{attribute:!1},name:{type:String},disabled:{type:Boolean},targetGone:{type:Boolean}}}static{this.styles=[m,V,h`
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
    `]}_value(){let n=this.target;return n===null?"":n.kind==="new_device"?"new":`${n.kind}:${n.id}`}_emit(n){this.dispatchEvent(new CustomEvent("pg-target",{detail:n,bubbles:!0,composed:!0}))}_onSelect(n){let e=n.target.value;if(e===""){this._emit({target:null});return}if(e==="new"){this._emit({target:{kind:"new_device",id:"",name:""}});return}let t=e.indexOf(":"),r=e.slice(0,t),a=e.slice(t+1);(r==="candidate"||r==="device")&&this._emit({target:{kind:r,id:a,name:""}})}_onName(n){this._emit({name:n.target.value})}_onRetry(){this.dispatchEvent(new CustomEvent("pg-retry",{bubbles:!0,composed:!0}))}_renderTargets(n){let e=this.targets,t=e?.candidates??[],r=e?.devices??[],a=this._value();return o`<select
      id="cap-target"
      ?disabled=${this.disabled||this.loading}
      aria-invalid=${this.targetGone?"true":d}
      .value=${a}
      @change=${this._onSelect}
    >
      <option value="" disabled selected=${a===""?"":d}>
        ${this.loading?i(n,"common.loading"):i(n,"cap.target.choose")}
      </option>
      <option value="new">${i(n,"cap.target.new")}</option>
      ${t.length>0?o`<optgroup label=${i(n,"group.candidates")}>
            ${t.map(l=>o`<option value=${`candidate:${l.id}`}>
                ${l.name??i(n,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:d}
      ${r.length>0?o`<optgroup label=${i(n,"group.devices")}>
            ${r.map(l=>o`<option value=${`device:${l.id}`}>
                ${l.name??i(n,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:d}
    </select>`}render(){let n=this.lang??"en",e=this.target?.kind==="new_device";return o`<section class="card">
      <h3 class="pg-heading">${i(n,"cap.target.heading")}</h3>
      ${this.error!==null?o`<div class="alert" role="alert">
            <span class="pg-body"
              >${i(n,"error.generic",{code:this.error})}</span
            >
            <pg-button
              variant="text"
              .label=${i(n,"error.retry")}
              @click=${this._onRetry}
            ></pg-button>
          </div>`:d}
      <label class="pg-term" for="cap-target">${i(n,"cap.target.field")}</label>
      ${this._renderTargets(n)}
      ${this.targetGone?o`<p class="field-error pg-label" role="alert">
            ${i(n,"cap.err.target")}
          </p>`:d}
      <p class="hint pg-label">${i(n,"cap.target.hint")}</p>
      ${e?o`<div class="field-row name-row">
            <label class="pg-term" for="cap-name"
              >${i(n,"confirm.field")}</label
            >
            <input
              id="cap-name"
              type="text"
              .value=${this.name}
              ?disabled=${this.disabled}
              @input=${this._onName}
            />
          </div>`:d}
    </section>`}};customElements.get("pg-capture-target")||customElements.define("pg-capture-target",wr);var yr=class extends g{static{this.properties={lang:{type:String},tz:{type:String},state:{type:String},reasonCode:{type:String},open:{attribute:!1},maxOpenMin:{type:Number},pending:{type:String},disabled:{type:Boolean},canStart:{type:Boolean},errorText:{type:String}}}static{this.styles=[m,h`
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
    `]}_emit(n){this.dispatchEvent(new CustomEvent(n,{bubbles:!0,composed:!0}))}_stateLabel(n){switch(this.state){case"recording":return i(n,"cap.live.state.recording");case"resolving":return i(n,"cap.live.state.resolving");case"done":return i(n,"cap.live.state.done");case"failed":return i(n,"cap.live.state.failed");case"cancelled":return i(n,"cap.live.state.cancelled");case"interrupted":return i(n,"cap.live.state.interrupted");default:return null}}_startButton(n,e){let t=this.pending==="start"?i(n,"cap.start_pending"):e;return o`<pg-button
      variant="filled"
      .label=${t}
      .disabled=${this.disabled||this.pending!==null||!this.canStart}
      @click=${()=>this._emit("pg-start")}
    ></pg-button>`}_renderIdle(n){return o`
      <p class="body pg-body">${i(n,"cap.live.idle")}</p>
      <div class="row">${this._startButton(n,i(n,"cap.start"))}</div>
    `}_renderRecording(n){let e=q(this.open?.started_ms??null,this.tz),t=this.open?.target?.name??i(n,"candidate.unnamed"),r=this.pending==="stop"?i(n,"cap.stop_pending"):i(n,"cap.stop");return o`
      <p class="body pg-body">
        ${i(n,"cap.live.recording",{time:e??i(n,"common.na"),min:this.maxOpenMin})}
      </p>
      <p class="body pg-label">${i(n,"cap.live.target_for",{name:t})}</p>
      <div class="row">
        <pg-button
          variant="filled"
          .label=${r}
          .disabled=${this.disabled||this.pending!==null}
          @click=${()=>this._emit("pg-stop")}
        ></pg-button>
        <pg-button
          variant="text"
          .label=${i(n,"cap.cancel")}
          .disabled=${this.disabled||this.pending!==null}
          @click=${()=>this._emit("pg-cancel")}
        ></pg-button>
      </div>
    `}_renderResolving(n){return o`
      <p class="body pg-body">${i(n,"cap.live.settling")}</p>
      <div class="row">
        <pg-button
          variant="text"
          .label=${i(n,"evidence.pending_action")}
          .disabled=${this.disabled}
          @click=${()=>this._emit("pg-check")}
        ></pg-button>
      </div>
    `}_renderFailed(n){let e=ta(this.reasonCode),t=i(n,e,{code:this.reasonCode??"unknown"});return o`
      <p class="body pg-body">${t}</p>
      <div class="row">${this._startButton(n,i(n,"cap.start"))}</div>
    `}render(){let n=this.lang??"en",e=this.state??"idle",t=this._stateLabel(n),r;return e==="recording"?r=this._renderRecording(n):e==="resolving"?r=this._renderResolving(n):e==="failed"||e==="cancelled"||e==="interrupted"?r=this._renderFailed(n):r=this._renderIdle(n),o`<section class="card">
      <h3 class="pg-heading">${i(n,"cap.live.heading")}</h3>
      ${t!==null?o`<pg-chip .label=${t}></pg-chip>`:d}
      ${r}
      ${this.errorText!==null?o`<p class="alert pg-body" role="alert">${this.errorText}</p>`:d}
      <p class="visually-hidden" role="status"></p>
    </section>`}};customElements.get("pg-live-capture")||customElements.define("pg-live-capture",yr);var qt=300,kr=class extends g{static{this.properties={lang:{type:String},tz:{type:String},mode:{type:String},view:{attribute:!1},trace:{attribute:!1},traceLoading:{type:Boolean},wide:{type:Boolean},disabled:{type:Boolean},preview:{attribute:!1},previewLoading:{type:Boolean},stale:{type:Boolean},creating:{type:Boolean},createError:{type:String},saved:{attribute:!1},resnap:{type:Boolean},createReady:{type:Boolean}}}static{this.styles=[m,h`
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
    `]}_emit(n){this.dispatchEvent(new CustomEvent(n,{bubbles:!0,composed:!0}))}get _failed(){let n=this.view?.state;return n==="failed"||n==="cancelled"||n==="interrupted"}_stateWord(n){switch(this.view?.state){case"failed":return i(n,"cap.live.state.failed");case"cancelled":return i(n,"cap.live.state.cancelled");case"interrupted":return i(n,"cap.live.state.interrupted");default:return null}}_sentence(n,e,t){if(e==="none"){if(t==="no_off_edge")return i(n,"cap.live.failed.no_off_edge");if(t==="no_edge_pair")return i(n,"cap.live.failed.no_edge_pair")}return i(n,`result.verdict_text.${e}`)}_renderTraceBox(n){if(this._failed||this.view?.rise_ms===null||this.view===null)return d;if(this.traceLoading)return o`<div class="trace-box" aria-busy="true">
        <span class="pg-body">${i(n,"common.loading")}</span>
      </div>`;let e=this.trace;if(e===null||!e.ok||e.state!=="ok"||e.trace===null){let p=e!==null&&e.ok&&e.state==="aged"?"traces.aged_tile":e!==null&&e.ok&&e.state==="error"?"chart.error":"chart.empty";return o`<div class="trace-box">
        <span class="pg-body">${i(n,p)}</span>
      </div>`}let t=this.view.rise_ms,r=this.view.fall_ms,a=t!==null?t-qt*1e3:null,l=r!==null?r+qt*1e3:e.trace.start_ms+e.trace.step_ms;if(a===null||l===null||l<=a)return o`<div class="trace-box">
        <span class="pg-body">${i(n,"chart.empty")}</span>
      </div>`;let c=this.wide?662:238,u=Be(a,l,this.tz,ln(c,l-a));return o`<pg-trace-chart
      mode="absolute"
      .trace=${e.trace}
      .fromMs=${a}
      .toMs=${l}
      .ticks=${u}
      .riseMs=${t}
      .fallMsAbs=${r}
      .maxW=${Math.max(e.trace.max_w??1,1)}
      .tz=${this.tz}
      .lang=${n}
      .ariaLabel=${i(n,"result.heading_settled")}
    ></pg-trace-chart>`}_renderPreviewTrace(n){let e=this.preview,t=e?.trace??null;if(e===null||t===null||e.rise_ms===null||e.fall_ms===null)return d;let r=e.rise_ms,a=e.fall_ms,l=r-qt*1e3,c=a+qt*1e3,u=this.wide?662:238,p=Be(l,c,this.tz,ln(u,c-l));return o`<pg-trace-chart
      mode="absolute"
      .trace=${t}
      .fromMs=${l}
      .toMs=${c}
      .ticks=${p}
      .riseMs=${r}
      .fallMsAbs=${a}
      .windowFromMs=${e.window_start_ms}
      .windowToMs=${e.window_end_ms}
      .maxW=${Math.max(t.max_w??1,1)}
      .tz=${this.tz}
      .lang=${n}
      .height=${this.wide?160:144}
      .ariaLabel=${i(n,"result.heading_preview")}
    ></pg-trace-chart>`}_renderValues(n,e){let t=i(n,"common.na"),r=q(e.rise_ms,this.tz)??t,a=q(e.fall_ms,this.tz)??t,l=H(e.step_w)??t,c=P(e.dur_s)??t,u=U(n,e.energy_wh)??t;return o`<dl class="values pg-body">
      <dt class="pg-term">${i(n,"result.on")}</dt>
      <dd>${r}</dd>
      <dt class="pg-term">${i(n,"result.off")}</dt>
      <dd>${a}</dd>
      <dt class="pg-term">${i(n,"runs.col.step")}</dt>
      <dd>${l}</dd>
      <dt class="pg-term">${i(n,"runs.col.duration")}</dt>
      <dd>${c}</dd>
      <dt class="pg-term">${i(n,"runs.col.energy")}</dt>
      <dd>${u}</dd>
    </dl>`}_renderSimilar(n,e){return o`<h4 class="pg-heading">${i(n,"result.similar_heading")}</h4>
      ${e.length===0?o`<p class="body pg-body">${i(n,"result.similar_none")}</p>`:e.map(t=>o`<div class="similar-row">
              <span class="pg-body wrap">${t.name??i(n,"candidate.unnamed")}</span>
              <pg-chip
                .label=${t.kind==="device"?i(n,"compare.kind_device"):i(n,"compare.kind_candidate")}
              ></pg-chip>
              <span class="pg-label"
                >${H(t.step_w)??i(n,"common.na")} ·
                ${P(t.dur_s)??i(n,"common.na")}</span
              >
            </div>`)}`}_renderTwin(n,e,t){if(!e||t===null||t===void 0)return d;let r=t.name??i(n,"candidate.unnamed");return o`<div class="body">
      <pg-chip .label=${i(n,"result.twin")}></pg-chip>
      <pg-notice .label=${i(n,"result.twin_text",{name:r})}></pg-notice>
    </div>`}_renderEarlier(n){let e=this.view?.earlier;if(e==null||e.n===null)return o`<p class="body pg-label">${i(n,"result.earlier_unavailable")}</p>`;let t=e.days??0,r=e.n===1?"result.earlier.one":"result.earlier.other";return o`<p class="body pg-label">
      ${i(n,r,{n:e.n,days:t})}
    </p>`}_renderTeaching(n){let e=this.view?.attached_as;return e==="target_gone"?o`<p class="body pg-label">${i(n,"result.target_gone")}</p>`:o`<p class="body pg-label">${i(n,e==="not_teaching"?"result.teaching_no":"result.teaching_yes")}</p>`}_renderActions(n){return o`<div class="actions">
      ${this._failed?d:o`<pg-button
            variant="outlined"
            .label=${i(n,"result.reassign")}
            .disabled=${this.disabled}
            @click=${()=>this._emit("pg-reassign")}
          ></pg-button>`}
      <pg-button
        variant="outlined"
        .label=${i(n,"result.delete")}
        .disabled=${this.disabled}
        @click=${()=>this._emit("pg-delete")}
      ></pg-button>
    </div>`}_renderLive(n){let e=this.view;if(e===null)return o`<section class="card">
        <h3 class="pg-heading">${i(n,"result.heading_settled")}</h3>
        <p class="body pg-body">${i(n,"cap.live.none")}</p>
      </section>`;let r=this._stateWord(n)??i(n,`result.verdict.${e.verdict??"none"}`),a=e.flags;return o`<section class="card">
      <h3 class="pg-heading">${i(n,"result.heading_settled")}</h3>
      <div class="row"><pg-chip .label=${r}></pg-chip></div>
      <p class="body pg-body">${this._sentence(n,e.verdict??"none",e.reason_code)}</p>
      ${!this._failed&&a.length>0?o`<ul class="flags pg-label">
            ${a.map(l=>o`<li>${i(n,`result.flag.${l}`)}</li>`)}
          </ul>`:d}
      ${this._failed?d:o`
            ${this._renderValues(n,e)} ${this._renderTraceBox(n)}
            ${this._renderSimilar(n,e.similar)} ${this._renderTwin(n,e.near_twin,e.twin)}
            ${this._renderEarlier(n)} ${this._renderTeaching(n)}
          `}
      ${this._renderActions(n)}
    </section>`}_renderPreviewLoading(n){return o`<section class="card" aria-busy="true">
      <h3 class="pg-heading" id="pg-preview-heading" tabindex="-1">
        ${i(n,"result.heading_preview")}
      </h3>
      <div class="ph verdict"></div>
      <div class="ph dl"></div>
      <div class="ph chart"></div>
    </section>`}_renderSaved(n){let e=this.saved?.name??i(n,"candidate.unnamed");return o`<section class="card" id="pg-saved" tabindex="-1">
      <h3 class="pg-heading">${i(n,"result.heading_preview")}</h3>
      <p class="body pg-body" role="status" id="pg-saved-msg">
        ${i(n,"result.created",{name:e})}
      </p>
      <div class="actions">
        <pg-button
          variant="text"
          .label=${i(n,"result.open_review")}
          @click=${()=>this._emit("pg-open-review")}
        ></pg-button>
      </div>
    </section>`}_renderPreview(n){if(this.saved!==null)return this._renderSaved(n);let e=this.preview;if(e===null)return this.previewLoading?this._renderPreviewLoading(n):d;let t=e.verdict??"none",r=this.previewLoading||this.creating,a=e.window_start_ms!==null&&e.window_end_ms!==null;return o`<section class="card" aria-busy=${r?"true":d}>
      <h3 class="pg-heading" id="pg-preview-heading" tabindex="-1">
        ${i(n,"result.heading_preview")}
      </h3>
      <div class="row">
        <pg-chip .label=${i(n,`result.verdict.${t}`)}></pg-chip>
        <span class="pg-label">${i(n,"result.nothing_saved")}</span>
        ${this.stale?o`<pg-chip .label=${i(n,"result.stale_chip")}></pg-chip>`:d}
        ${this.resnap?o`<pg-chip .label=${i(n,"result.resnap_chip")}></pg-chip>`:d}
      </div>
      ${this.resnap?o`<p class="body pg-body status" role="status" id="pg-resnap" tabindex="-1">
            ${i(n,"result.resnap")}
          </p>`:d}
      <p class="body pg-body">${this._sentence(n,t,e.reason_code)}</p>
      ${e.flags.length>0?o`<ul class="flags pg-label">
            ${e.flags.map(l=>o`<li>${i(n,`result.flag.${l}`)}</li>`)}
          </ul>`:d}
      ${this._renderValues(n,e)}
      ${a?o`<p class="body pg-label">
            ${i(n,"result.window_echo",{from:q(e.window_start_ms,this.tz)??"",to:q(e.window_end_ms,this.tz)??""})}
          </p>`:d}
      ${this._renderPreviewTrace(n)}
      ${this._renderSimilar(n,e.similar)}
      ${this._renderTwin(n,e.near_twin,e.twin)}
      ${this.createError!==null?o`<p class="alert pg-body" role="alert">${this.createError}</p>`:d}
      ${t==="none"?o`<p class="body pg-label">${i(n,"result.create_none_hint")}</p>`:o`<div class="actions">
            <pg-button
              variant="filled"
              .label=${i(n,this.creating?"result.create_pending":"result.create")}
              .disabled=${!this.createReady}
              @click=${()=>this._emit("pg-create")}
            ></pg-button>
          </div>`}
    </section>`}render(){let n=this.lang??"en";return this.mode==="preview"?this._renderPreview(n):this._renderLive(n)}};customElements.get("pg-capture-result")||customElements.define("pg-capture-result",kr);var xr=class extends g{constructor(){super(...arguments);this._plotW=1;this._plotH=1;this._ro=null;this._downX=0;this._downY=0;this._dragging=!1;this._dragToX=0;this._raf=null;this._dragStartX=0;this._handleWhich=null;this._handleGrabDx=0;this._handleStartDraft=null;this._onToggleArm=()=>{this._armed=!this._armed,this._emit("pg-arm",this._armed)};this._onDrawPointerDown=e=>{if(this.disabled||e.pointerType==="touch"&&!this._armed)return;let t=e.currentTarget;t.setPointerCapture(e.pointerId);let r=t.getBoundingClientRect();this._dragging=!0,this._downX=e.clientX-r.left,this._downY=e.clientY-r.top,this._dragStartX=this._downX,this._dragToX=this._downX};this._onDrawPointerMove=e=>{if(!this._dragging)return;let r=e.currentTarget.getBoundingClientRect();this._dragToX=e.clientX-r.left,this._raf===null&&(this._raf=requestAnimationFrame(()=>{this._raf=null,this._paintDrag(this._dragStartX,this._dragToX)}))};this._finishDrag=(e,t)=>{if(!this._dragging)return;this._dragging=!1;let r=e.currentTarget;try{r.releasePointerCapture(e.pointerId)}catch{}if(this._raf!==null&&(cancelAnimationFrame(this._raf),this._raf=null),t){this.requestUpdate();return}e.pointerType;let a=Pi(this._dragStartX,this._dragToX,this._plotW,this._view);if(a===null){this.draft===null&&(this._tooShort=!0),this.requestUpdate();return}this._tooShort=!1,this._armed=!1,this._emit("pg-draft",a)};this._tooShort=!1;this._onDrawPointerUp=e=>{this._finishDrag(e,!1)};this._onDrawPointerCancel=e=>{this._finishDrag(e,!0)};this._onHandleKey=(e,t)=>{if(this.draft===null)return;let r=Mi(t.key,t.shiftKey,e,this.draft,this._view);r!==this.draft&&(t.preventDefault(),this._emit("pg-draft",r))};this._onHandlePointerDown=(e,t)=>{if(this.disabled||this.draft===null)return;let r=e==="start"?this.draft.start.ms:this.draft.end.ms;if(r===null)return;let a=this.renderRoot.querySelector(".overlay");if(a===null)return;let l=a.getBoundingClientRect();this._handleGrabDx=t.clientX-l.left-be(r,this._plotW,this._view),t.currentTarget.setPointerCapture(t.pointerId),this._handleWhich=e,this._handleStartDraft=this.draft};this._onHandlePointerMove=e=>{if(this._handleWhich===null||this.draft===null)return;let t=this.renderRoot.querySelector(".overlay");if(t===null)return;let r=t.getBoundingClientRect(),a=e.clientX-r.left,l=Ai(this.draft,this._handleWhich,a-this._handleGrabDx,this._plotW,this._view);(l.start.ms!==this.draft.start.ms||l.end.ms!==this.draft.end.ms)&&this._emit("pg-draft",l)};this._onHandlePointerUp=e=>{if(this._handleWhich!==null){try{e.currentTarget.releasePointerCapture(e.pointerId)}catch{}this._handleWhich=null,this._handleStartDraft=null}};this._onHandlePointerCancel=e=>{if(this._handleWhich===null)return;try{e.currentTarget.releasePointerCapture(e.pointerId)}catch{}let t=this._handleStartDraft;this._handleWhich=null,this._handleStartDraft=null,t!==null&&this._emit("pg-draft",t)};this._onInputChange=(e,t)=>{let r=this.draft??{start:{ms:null,typed:null},end:{ms:null,typed:null}},a=t.target.value,l=qi(a,this.tz),c=e==="start"?{start:l,end:r.end}:{start:r.start,end:l},u=Vi(c,this._view);u!==null&&this._emit("pg-pan",u),this._emit("pg-draft",c)};this._onClear=()=>{this._tooShort=!1,this._emit("pg-draft",null)};this._onPreview=()=>{this.previewReason!==null||this.previewPending||this.disabled||this._emit("pg-preview",void 0)};this._onKeyDown=e=>{e.key==="Escape"&&this._armed&&(this._armed=!1,e.stopPropagation())}}static{this.properties={lang:{type:String},tz:{type:String},rangeS:{type:Number},wide:{type:Boolean},viewFrom:{type:Number},viewTo:{type:Number},bufferStartMs:{type:Number},draft:{attribute:!1},swapping:{type:Boolean},disabled:{type:Boolean},previewReason:{type:String},previewPending:{type:Boolean},previewError:{type:String},previewErrorCode:{type:String},_armed:{state:!0}}}static{this.styles=[m,V,h`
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
    `]}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure())),this.addEventListener("keydown",this._onKeyDown)}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null,this.removeEventListener("keydown",this._onKeyDown),this._raf!==null&&(cancelAnimationFrame(this._raf),this._raf=null)}updated(){let e=this.renderRoot.querySelector(".overlay");e&&this._ro&&this._ro.observe(e),this._measure(),this._paintBand()}_measure(){let e=this.renderRoot.querySelector(".overlay");if(e){let t=e.getBoundingClientRect();t.width>0&&t.height>0&&(this._plotW=t.width,this._plotH=t.height)}}willUpdate(e){e.has("rangeS")&&!this._drawEnabled&&(this._armed=!1)}get _drawEnabled(){return Xe(this.rangeS)}get _view(){return{from:this.viewFrom,to:this.viewTo}}_emit(e,t){this.dispatchEvent(new CustomEvent(e,{detail:t,bubbles:!0,composed:!0}))}_paintBand(){let e=this.renderRoot.querySelector(".overlay");if(e===null||!this._drawEnabled||this._dragging)return;let t=e.querySelector(".band-fill"),r=e.querySelector(".band-edge.start"),a=e.querySelector(".band-edge.end");if(t===null||r===null||a===null)return;let l=zi(this.draft,this._plotW,this._view),c=l?l.startX:0,u=l?l.endX:0;t.setAttribute("x",String(l?l.x:0)),t.setAttribute("width",String(l?l.w:0)),r.setAttribute("x1",String(c)),r.setAttribute("x2",String(c)),a.setAttribute("x1",String(u)),a.setAttribute("x2",String(u)),e.style.setProperty("--pg-hs-x",`${c}px`),e.style.setProperty("--pg-he-x",`${u}px`)}_paintDrag(e,t){let r=this.renderRoot.querySelector(".overlay");if(r===null)return;let a=Math.max(0,Math.min(this._plotW,e)),l=Math.max(0,Math.min(this._plotW,t)),c=Math.min(a,l),u=Math.abs(l-a),p=r.querySelector(".band-fill"),f=r.querySelector(".band-edge.start"),_=r.querySelector(".band-edge.end");p?.setAttribute("x",String(c)),p?.setAttribute("width",String(u)),f?.setAttribute("x1",String(a)),f?.setAttribute("x2",String(a)),_?.setAttribute("x1",String(l)),_?.setAttribute("x2",String(l))}get _invalidEdges(){let e=this.previewErrorCode;if(e===null)return{start:!1,end:!1};if(e==="ambiguous_local_time"||e==="nonexistent_local_time"){let t=(this.draft?.start.typed??null)!==null,r=(this.draft?.end.typed??null)!==null;if(t!==r)return{start:t,end:r}}return{start:!0,end:!0}}_overlay(){let e=this.draft,t=e?.start.ms??null,r=e?.end.ms??null,a=t===null?null:be(t,this._plotW,this._view),l=r===null?null:be(r,this._plotW,this._view),c=this.swapping;return o`<div
      class="overlay ${this.wide?"wide":"short"}"
      ?hidden=${c}
      aria-hidden=${c?"true":d}
    >
      <svg class="band-svg" preserveAspectRatio="none" aria-hidden="true">
        <rect class="band-fill" x="0" y="0" width="0" height="100%"></rect>
        <line class="band-edge start" x1="0" y1="0" x2="0" y2="100%"></line>
        <line class="band-edge end" x1="0" y1="0" x2="0" y2="100%"></line>
        ${this._armed?S`<rect class="armed-outline" x="0" y="0" width="100%" height="100%"></rect>`:d}
      </svg>
      <div
        class="draw-layer"
        data-armed=${this._armed?"true":"false"}
        aria-hidden=${a===null&&l===null?"true":d}
        @pointerdown=${this._onDrawPointerDown}
        @pointermove=${this._onDrawPointerMove}
        @pointerup=${this._onDrawPointerUp}
        @pointercancel=${this._onDrawPointerCancel}
      ></div>
      ${a!==null?o`<button
            class="handle start"
            type="button"
            role="slider"
            tabindex="0"
            aria-label=${i(this.lang??"en","win.handle_start")}
            aria-valuemin=${this.viewFrom}
            aria-valuemax=${this.viewTo}
            aria-valuenow=${t??this.viewFrom}
            aria-valuetext=${q(t,this.tz)??""}
            @keydown=${u=>this._onHandleKey("start",u)}
            @pointerdown=${u=>this._onHandlePointerDown("start",u)}
            @pointermove=${this._onHandlePointerMove}
            @pointerup=${this._onHandlePointerUp}
            @pointercancel=${this._onHandlePointerCancel}
          >
            <span class="grip"></span>
          </button>`:d}
      ${l!==null?o`<button
            class="handle end"
            type="button"
            role="slider"
            tabindex="0"
            aria-label=${i(this.lang??"en","win.handle_end")}
            aria-valuemin=${this.viewFrom}
            aria-valuemax=${this.viewTo}
            aria-valuenow=${r??this.viewTo}
            aria-valuetext=${q(r,this.tz)??""}
            @keydown=${u=>this._onHandleKey("end",u)}
            @pointerdown=${u=>this._onHandlePointerDown("end",u)}
            @pointermove=${this._onHandlePointerMove}
            @pointerup=${this._onHandlePointerUp}
            @pointercancel=${this._onHandlePointerCancel}
          >
            <span class="grip"></span>
          </button>`:d}
    </div>`}_status(e){let t=this.draft,r=t===null?null:Bi(t);if(t===null||r===null)return this._tooShort?o`<p class="status pg-label" role="status">
          ${i(e,"win.too_short_drag")}
        </p>`:o`<p class="status pg-label" role="status">
        ${i(e,"win.status_none")}
      </p>`;let a=q(t.start.ms,this.tz)??"",l=q(t.end.ms,this.tz)??"",c=P(r===null?null:r/1e3)??"";return o`<p class="status pg-label wrap" role="status">
        ${i(e,"win.status_set",{from:a,to:l,duration:c})}
      </p>
      <p class="pg-label">${i(e,"win.span",{duration:c})}</p>`}_inputs(e){let t=this.draft,r=t===null?"":t.start.typed??qe(t.start.ms,this.tz)??"",a=t===null?"":t.end.typed??qe(t.end.ms,this.tz)??"",l=this._invalidEdges;return o`<div class="inputs">
      <label class="field-row">
        <span class="pg-label">${i(e,"win.start")}</span>
        <input
          type="datetime-local"
          step="30"
          .value=${r}
          ?disabled=${this.disabled}
          aria-invalid=${l.start?"true":d}
          @change=${c=>this._onInputChange("start",c)}
        />
      </label>
      <label class="field-row">
        <span class="pg-label">${i(e,"win.end")}</span>
        <input
          type="datetime-local"
          step="30"
          .value=${a}
          ?disabled=${this.disabled}
          aria-invalid=${l.end?"true":d}
          @change=${c=>this._onInputChange("end",c)}
        />
      </label>
    </div>
    <p class="field-hint pg-label">${i(e,"win.tz",{tz:this.tz})}</p>`}_actions(e){let t=this.previewReason;return o`${this.previewError!==null?o`<p class="alert pg-body" role="alert">${this.previewError}</p>`:d}
      <div class="row">
        <button
          class="preview"
          type="button"
          aria-disabled=${t!==null?"true":"false"}
          aria-describedby=${t!==null?"pg-preview-reason":d}
          @click=${this._onPreview}
        >
          ${this.previewPending?i(e,"win.preview_pending"):i(e,"win.preview")}
        </button>
        ${t!==null?o`<span class="visually-hidden" id="pg-preview-reason">${t}</span>`:d}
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
      ${this._armed?o`<p class="pg-label">${i(e,"win.armed_hint")}</p>`:d}
      ${this._status(e)} ${this._inputs(e)} ${this._actions(e)}
    </div>`:o`<div class="controls">
        <p class="pg-body">${i(e,"win.zoom_hint")}</p>
      </div>`}};customElements.get("pg-window-select")||customElements.define("pg-window-select",xr);var Lo=[{value:"3600",label:"1 h"},{value:"21600",label:"6 h"},{value:"86400",label:"24 h"},{value:"604800",label:"7 d"}],Ql=10*6e4,ed=0,$r=class extends g{constructor(){super(...arguments);this._w=0;this._ro=null;this._uid=`pg-resi-gap-${ed+=1}`;this._onSegment=e=>{let t=Number(e.detail);Number.isFinite(t)&&t!==this.rangeS&&this._emit("pg-range",t)};this._onEarlier=()=>{let e=this.answer;e!==null&&this._emit("pg-page",e.start_ms)};this._onLater=()=>{let e=this.answer;e!==null&&this._emit("pg-page",e.end_ms+this.rangeS*1e3)};this._onRetry=()=>{this._emit("pg-residual-retry",null)};this._onPlotPointerUp=e=>{if(Xe(this.rangeS))return;let t=this.answer;if(t===null)return;let r=e.clientX-this._downX,a=e.clientY-this._downY;if(!eo(r,a))return;let l=Cn(this._w),c=e.currentTarget.getBoundingClientRect(),u=e.clientX-c.left-X.left,p=l.w>0?Math.min(1,Math.max(0,u/l.w)):0,f=t.start_ms+p*(t.end_ms-t.start_ms),_=to(f,t.buffer_start_ms,Math.max(t.end_ms,Date.now()));this._emit("pg-zoom",_)};this._downX=0;this._downY=0;this._onPlotPointerDown=e=>{this._downX=e.clientX,this._downY=e.clientY}}static{this.properties={lang:{type:String},tz:{type:String},rangeS:{type:Number},answer:{attribute:!1},loading:{type:Boolean},error:{type:String},draft:{attribute:!1},snapped:{attribute:!1},previewReason:{type:String},previewPending:{type:Boolean},previewError:{type:String},previewErrorCode:{type:String}}}static{this.styles=[m,h`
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
    `]}connectedCallback(){super.connectedCallback(),typeof ResizeObserver<"u"&&(this._ro=new ResizeObserver(()=>this._measure()))}disconnectedCallback(){super.disconnectedCallback(),this._ro?.disconnect(),this._ro=null}firstUpdated(){this._observe(),this._measure()}updated(){this._observe(),this._measure()}_observe(){this._ro&&this._ro.observe(this)}_measure(){let e=Math.round(this.getBoundingClientRect().width);e!==this._w&&(this._w=e,this.requestUpdate())}get _narrow(){return this._w>0&&this._w<540}_emit(e,t){this.dispatchEvent(new CustomEvent(e,{detail:t,bubbles:!0,composed:!0}))}get _hasData(){let e=this.answer?.trace;return e==null?!1:e.w.some(t=>t!==null)}_yOfFactory(e,t,r){let a=X.top;return l=>a+r-(l-e)/(t-e)*r}_chart(){let e=this.lang??"en",t=this.tz??"UTC",r=this.answer;if(r===null)return d;let a=r.trace;if(a===null)return d;let l=Math.max(1,this._w),c=Cn(l),u=l>=540?240:200,p=X.left,f=X.top,_=r.start_ms,y=r.end_ms,k=Math.max(1,y-_),R=Ga(a.min_w??0,a.max_w??1),T=l>=540?4:3,B=z=>p+Lt(z,_,y,c.w),C=this._yOfFactory(R.lo,R.hi,c.h),b=Rt(a),D=b.map(z=>z.w===null?null:{x:B(z.t),y:C(z.w)}),ne=me(D),A=b.map(z=>({t:z.t-_,w:z.w})),fe=Et(A,k,c.w),M=ge(R.hi,T,R.lo),ae=ro(y,this.rangeS,c.w,t),rt=io(ae,t,k,c.w),di=this.rangeS===604800,Qo=!Xe(this.rangeS);return o`
      <figure>
        <svg
          width=${l}
          height=${u}
          viewBox="0 0 ${l} ${u}"
          role="img"
          aria-label=${this._ariaLabel(e)}
          class=${Qo?"plot zoom":"plot"}
          @pointerdown=${this._onPlotPointerDown}
          @pointerup=${this._onPlotPointerUp}
        >
          <defs>
            <pattern id=${this._uid} width="4" height="4" patternUnits="userSpaceOnUse">
              <circle cx="1" cy="1" r="0.5" fill="var(--pg-chart-hatch)"></circle>
            </pattern>
          </defs>
          ${M.map(z=>S`<line
              class="gridline"
              x1=${p}
              y1=${C(z)}
              x2=${p+c.w}
              y2=${C(z)}
              vector-effect="non-scaling-stroke"
            ></line>`)}
          ${fe.map(z=>S`<rect
              x=${p+z.x}
              y=${f}
              width=${z.w}
              height=${c.h}
              fill=${`url(#${this._uid})`}
            ></rect>`)}
          ${ne?S`<path class="series" d=${ne} vector-effect="non-scaling-stroke"></path>`:d}
          ${this._snappedLines(_,y,B,f,c.h)}
          ${S`<line class="axis" x1=${p} y1=${C(0)} x2=${p+c.w} y2=${C(0)} vector-effect="non-scaling-stroke"></line>`}
          ${S`<line class="axis" x1=${p} y1=${f} x2=${p} y2=${f+c.h} vector-effect="non-scaling-stroke"></line>`}
          ${S`<text x=${p-8} y=${f-6} text-anchor="end">${i(e,"chart.unit")}</text>`}
          ${M.map(z=>S`<text x=${p-8} y=${C(z)+4} text-anchor="end"
              >${Math.round(z)}</text
            >`)}
          ${ae.map((z,el)=>{let it=B(z),It=rt[el]?gt(z,t,e):null,tl=di?It??"":q(z,t)?.slice(0,5)??"";return S`<g>
              <line
                class="tick"
                x1=${it}
                y1=${C(0)}
                x2=${it}
                y2=${C(0)+4}
                stroke="var(--pg-chart-axis)"
                stroke-width="1"
                vector-effect="non-scaling-stroke"
              ></line>
              <text x=${it} y=${f+c.h+16} text-anchor="middle">${tl}</text>
              ${!di&&It?S`<text x=${it} y=${f+c.h+28} text-anchor="middle">${It}</text>`:d}
            </g>`})}
        </svg>
        <pg-window-select
          .lang=${e}
          .tz=${t}
          .rangeS=${this.rangeS}
          .wide=${l>=540}
          .viewFrom=${_}
          .viewTo=${y}
          .bufferStartMs=${r.buffer_start_ms}
          .draft=${this.draft}
          .swapping=${this.loading}
          .previewReason=${this.previewReason}
          .previewPending=${this.previewPending}
          .previewError=${this.previewError}
          .previewErrorCode=${this.previewErrorCode}
        ></pg-window-select>
      </figure>
    `}_ariaLabel(e){let t=this.answer;if(t===null)return"";let r=q(t.start_ms,this.tz)??"",a=q(t.end_ms,this.tz)??"",l=t.trace?.min_w??0,c=t.trace?.max_w??0,u=i(e,"chart.residual_summary",{from:r,to:a,min:Math.round(l),max:Math.round(c)}),p=t.trace?.gaps??0;return p===1?u+=" "+i(e,"chart.residual_gaps.one"):p>1&&(u+=" "+i(e,"chart.residual_gaps.other",{n:p})),u}_legend(e){let t=this.answer?.trace?.gaps??0;return o`<div class="legend pg-label">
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
          >`:d}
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
          >`:d}
    </div>`}_footer(e){let t=this.answer;if(t===null)return d;let r=q(t.loaded_at_ms,this.tz);return o`<p class="footer pg-label">
      ${i(e,"chart.loaded_at",{time:r??""})} ·
      ${i(e,"win.tz",{tz:this.tz})}
    </p>`}_controls(e){let t=this.answer,r=Date.now(),a=t!==null&&Tn(t.start_ms,t.buffer_start_ms),l=t!==null&&no(t.end_ms,r),c=t!==null?O(t.start_ms,t.end_ms,this.tz,e)??"":"",u=t!==null&&t.buffer_start_ms!==null&&!Tn(t.start_ms,t.buffer_start_ms);return o`
      <div class="controls">
        <pg-segmented
          .options=${Lo}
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
            aria-disabled=${a?d:"true"}
            ?disabled=${!a}
            @click=${this._onEarlier}
          >
            <pg-icon icon="chevron-left"></pg-icon>
          </button>
          <span class="readout pg-label wrap">${c}</span>
          <button
            class="page-button"
            type="button"
            aria-label=${i(e,"win.later")}
            aria-disabled=${l?d:"true"}
            ?disabled=${!l}
            @click=${this._onLater}
          >
            <pg-icon icon="chevron-right"></pg-icon>
          </button>
        </div>
      </div>
      ${u?o`<p class="pg-label" role="status">
            ${i(e,"win.buffer_start",{when:x(t.buffer_start_ms,this.tz,e)??""})}
          </p>`:d}
    `}_staleNotice(e){let t=this.answer;return t===null||t.newest_ms===null||t.loaded_at_ms-t.newest_ms<=Ql?d:o`<pg-notice
      .label=${i(e,"chart.stale_buffer",{when:x(t.newest_ms,this.tz,e)??""})}
    ></pg-notice>`}_snappedLines(e,t,r,a,l){let c=this.snapped;if(c===null)return d;let u=[];for(let p of[c.rise_ms,c.fall_ms])p!==null&&p>=e&&p<=t&&u.push(r(p));return u.length===0?d:u.map(p=>S`<line
          class="snapped"
          x1=${p}
          y1=${a}
          x2=${p}
          y2=${a+l}
          vector-effect="non-scaling-stroke"
        ></line>`)}render(){let e=this.lang??"en",t=this.answer===null&&this.loading,r=`chart-box ${this._w>=540?"tall":"short"}`;return o`<section class="card">
      <h3 class="pg-heading">${i(e,"win.heading")}</h3>
      <p class="intro pg-body">${i(e,"win.intro")}</p>
      ${this._controls(e)} ${this._staleNotice(e)}
      <div aria-busy=${this.loading?"true":d}>
        ${t?o`<div class=${r}>
              <span class="pg-label">${i(e,"common.loading")}</span>
            </div>`:this.error!==null?o`<div class=${r}>
                <span class="pg-body">${i(e,"chart.error")}</span>
              </div>
              <pg-button
                class="retry"
                variant="outlined"
                .label=${i(e,"error.retry")}
                @click=${this._onRetry}
              ></pg-button>`:this._hasData?o`${this._chart()} ${this._legend(e)}`:o`<div class=${r}>
                  <span class="pg-body">${i(e,"chart.empty")}</span>
                </div>`}
      </div>
      ${this.loading&&this.answer!==null?o`<p class="pg-label" role="status">
            ${i(e,"win.loading_range",{range:Lo.find(a=>Number(a.value)===this.rangeS)?.label??""})}
          </p>`:d}
      ${this._footer(e)}
    </section>`}};customElements.get("pg-residual-chart")||customElements.define("pg-residual-chart",$r);var Sr=class extends g{static{this.properties={lang:{type:String},tz:{type:String},wide:{type:Boolean},targets:{attribute:!1},targetsLoading:{type:Boolean},targetsError:{type:String},open:{attribute:!1},latest:{attribute:!1},trace:{attribute:!1},traceLoading:{type:Boolean},state:{type:String},reasonCode:{type:String},maxOpenMin:{type:Number},target:{attribute:!1},name:{type:String},targetGone:{type:Boolean},pending:{type:String},canStart:{type:Boolean},errorText:{type:String},disabled:{type:Boolean},rangeS:{type:Number},residual:{attribute:!1},residualLoading:{type:Boolean},residualError:{type:String},draft:{attribute:!1},preview:{attribute:!1},previewLoading:{type:Boolean},previewError:{type:String},previewErrorCode:{type:String},previewReason:{type:String},stale:{type:Boolean},creating:{type:Boolean},createError:{type:String},saved:{attribute:!1},resnap:{type:Boolean},createReady:{type:Boolean}}}static{this.styles=[m,h`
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
    `]}render(){let n=this.lang??"en";return o`<div class="panes">
      <div class="left">
        <pg-capture-target
          .lang=${n}
          .targets=${this.targets}
          .loading=${this.targetsLoading}
          .error=${this.targetsError}
          .target=${this.target}
          .name=${this.name}
          .targetGone=${this.targetGone}
          .disabled=${this.disabled}
        ></pg-capture-target>
        <pg-live-capture
          .lang=${n}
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
          .lang=${n}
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
          .lang=${n}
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
          .lang=${n}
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
    </div>`}};customElements.get("pg-capture-tab")||customElements.define("pg-capture-tab",Sr);var Er=class extends g{constructor(){super(...arguments);this._onClick=e=>{this._locked()&&e.preventDefault()};this._onChange=e=>{let t=e.target;if(this._locked()){t.checked=this.window===!0;return}this.dispatchEvent(new CustomEvent("pg-share-consent",{detail:{window:t.checked},bubbles:!0,composed:!0}))}}static{this.properties={lang:{type:String},window:{type:Boolean},pending:{type:Boolean},offline:{type:Boolean}}}static{this.styles=[m,h`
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

      .content {
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .heading,
      .body,
      .saving {
        margin: 0;
      }

      .body {
        color: var(--pg-text);
      }

      .saving {
        color: var(--pg-text-2);
      }

      .group {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      /* The pg-merge-dialog row geometry, unchanged: a native checkbox keeps its
         semantics and keyboard behaviour, its hit target is the 44 px box at the
         row's start, and the .mark span draws the 18 px box the row shows. The
         label wraps the whole row, so the full row stays clickable. */
      .row {
        position: relative;
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        padding: 8px 12px;
        cursor: pointer;
      }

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

      .row input[aria-disabled="true"],
      .row input[aria-disabled="true"] ~ * {
        cursor: not-allowed;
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

      .label {
        min-width: 0;
        overflow-wrap: anywhere;
        color: var(--pg-text);
      }

      /* The upload note (UI-SPEC S49): 16 px under the body (the group's 8 px
         gap plus 8 px), wraps and grows, no fixed height. */
      pg-notice.upload-note {
        margin-block-start: 8px;
      }
    `]}_locked(){return this.pending===!0||this.offline===!0}updated(){let e=this.renderRoot.querySelector("input[type='checkbox']");e!==null&&!this._locked()&&(e.checked=this.window===!0)}render(){let e=this.lang??"en";return o`<section class="card"><div class="content">
      <h3 class="heading pg-heading">${i(e,"share.consent.heading")}</h3>
      <div class="group">
        <label class="row">
          <input
            type="checkbox"
            .checked=${this.window===!0}
            aria-disabled=${this._locked()?"true":d}
            aria-describedby="consent-body"
            @click=${this._onClick}
            @change=${this._onChange}
          />
          <span class="mark" aria-hidden="true"></span>
          <span class="label pg-body">${i(e,"share.consent.label")}</span>
        </label>
        <p class="body pg-body" id="consent-body">${i(e,"share.consent.body")}</p>
        <pg-notice class="upload-note" .label=${i(e,"share.consent.upload_note")}></pg-notice>
        ${this.pending?o`<p class="saving pg-label">${i(e,"share.consent.saving")}</p>`:d}
      </div>
    </div></section>`}};customElements.get("pg-share-consent-card")||customElements.define("pg-share-consent-card",Er);function Co(s){return Ue.includes(s)}var Rr=class extends g{static{this.properties={lang:{type:String},rows:{attribute:!1},pending:{type:Boolean},offline:{type:Boolean}}}static{this.styles=[m,V,h`
      :host {
        display: block;
        container-type: inline-size;
        container-name: card;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container card (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      /* The content box is the second container, so the CW >= 540 grid measures
         the width the rows really have. */
      .content {
        container-type: inline-size;
        container-name: content;
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .heading,
      .body,
      .summary {
        margin: 0;
      }

      .summary {
        color: var(--pg-text-2);
      }

      .list {
        margin: 0;
        padding: 0;
        list-style: none;
      }

      .item {
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding-block: 16px;
        border-bottom: 1px solid var(--pg-divider);
      }

      .item:first-child {
        padding-block-start: 0;
      }

      .item:last-child {
        padding-block-end: 0;
        border-bottom: 0;
      }

      .name-block {
        min-width: 0;
        display: flex;
        flex-direction: column;
        gap: 4px;
      }

      .name-line {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 8px;
      }

      .name {
        min-width: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        color: var(--pg-text);
      }

      .meta {
        margin: 0;
        color: var(--pg-text-2);
        font-variant-numeric: tabular-nums;
        overflow-wrap: anywhere;
      }

      select {
        box-sizing: border-box;
        inline-size: 100%;
        min-width: 0;
      }

      .confirm {
        display: flex;
        flex-direction: column;
        width: 100%;
      }

      /* From CW 540 the list is one three-column grid (the name block, the
         select, 176 px being 4 x 44, and Confirm) whose rows sit on a subgrid,
         so the selects line up whether or not a row carries Confirm; below it
         each row stacks, the controls full width, 8 px apart. */
      @container content (min-width: 540px) {
        .list {
          display: grid;
          grid-template-columns: minmax(0, 1fr) minmax(176px, 240px) auto;
          column-gap: 16px;
        }

        .item {
          display: grid;
          grid-template-columns: subgrid;
          grid-column: 1 / -1;
          align-items: center;
        }

        .confirm {
          display: block;
          width: auto;
        }
      }
    `]}_locked(){return this.pending===!0||this.offline===!0}_name(n,e){return e.name??i(n,"candidate.unnamed")}_categoryLabel(n,e){return Co(e)?i(n,`share.category.${e}`):i(n,"share.category.unrecognised",{code:e})}_emit(n,e,t){this.dispatchEvent(new CustomEvent("pg-share-category",{detail:{kind:n.kind,id:n.id,category:e,expect:n.expect,confirm:t},bubbles:!0,composed:!0}))}_onSelect(n,e){let t=e.target;if(this._locked()||t.value===n.category){t.value=n.category;return}this._emit(n,t.value,!1)}_onConfirm(n){this._locked()||this._emit(n,n.category,!0)}_select(n,e){return Array.from(this.renderRoot.querySelectorAll("select")).find(r=>r.dataset.kind===n&&r.dataset.id===e)??null}focusCategorySelect(n,e){this.updateComplete.then(()=>{this._select(n,e)?.focus()})}updated(){if(this._locked())return;let n=this.rows??[];for(let e of n){let t=this._select(e.kind,e.id);t!==null&&t.value!==e.category&&(t.value=e.category)}}_row(n,e){let t=this._name(n,e),r=Co(e.category),a=this._locked(),l=e.n_runs===null||e.n_runs===void 0?i(n,"common.na"):L(n,"row.runs",e.n_runs),c=i(n,e.category_source==="user"?"share.catsrc.user":"share.catsrc.llm");return o`<li class="item">
      <div class="name-block">
        <div class="name-line">
          <span class="name pg-body">${t}</span>
          <pg-chip
            .label=${i(n,e.kind==="candidate"?"share.kind.candidate":"share.kind.device")}
          ></pg-chip>
        </div>
        <p class="meta pg-label">${l} · ${c}</p>
      </div>
      <select
        aria-label=${i(n,"share.cat.select_aria",{name:t})}
        data-kind=${e.kind}
        data-id=${e.id}
        ?disabled=${a}
        @change=${u=>this._onSelect(e,u)}
      >
        ${r?d:o`<option value=${e.category} selected disabled>${this._categoryLabel(n,e.category)}</option>`}
        ${Ue.map(u=>o`<option value=${u} ?selected=${e.category===u}>${i(n,`share.category.${u}`)}</option>`)}
      </select>
      ${e.category_source==="llm"?o`<pg-button
            class="confirm"
            variant="text"
            .label=${i(n,this.pending?"share.cat.saving":"share.cat.confirm")}
            .ariaLabel=${i(n,"share.cat.confirm_aria",{category:this._categoryLabel(n,e.category),name:t})}
            .disabled=${a}
            @click=${()=>this._onConfirm(e)}
          ></pg-button>`:d}
    </li>`}render(){let n=this.rows??[];if(n.length===0)return d;let e=this.lang??"en",t=ea(n);return o`<section class="card"><div class="content">
      <h3 class="heading pg-heading">${i(e,"share.cat.heading")}</h3>
      <p class="body pg-body">${i(e,"share.cat.body")}</p>
      <p class="summary pg-label">${i(e,"share.cat.summary",{auto:t.auto,user:t.user})}</p>
      ${t.unknown>0?o`<pg-notice .label=${L(e,"share.cat.unknown",t.unknown)}></pg-notice>`:d}
      <ul class="list">
        ${n.map(r=>this._row(e,r))}
      </ul>
    </div></section>`}};customElements.get("pg-share-categories-card")||customElements.define("pg-share-categories-card",Rr);function Re(s){return typeof s=="number"&&Number.isFinite(s)}function tt(s,n,e){let t=new Intl.PluralRules(s).select(e),r=`${n}.${t==="one"?"one":"other"}`;return i(s,r,{n:new Intl.NumberFormat(s).format(e)})}var Lr=class extends g{constructor(){super(...arguments);this._onBuild=()=>{this.offline||this._building()||this._emit("pg-share-build")};this._onDownload=()=>{if(this.offline||this.downloadPending||this._building())return;let e=this.state;!e||e.build===null||j(e)!=="ready"||this._emit("pg-share-download")};this._onCopy=async()=>{let e=this.state?.build?.build_id;if(this.offline||!e)return;let t=!1,r=typeof navigator>"u"?void 0:navigator.clipboard;if(r&&typeof r.writeText=="function")try{await r.writeText(e),t=!0}catch{t=!1}t||(t=this._copyBySelection()),this._emit("pg-share-copied",{ok:t})}}static{this.properties={lang:{type:String},state:{attribute:!1},statusLine:{type:String},downloadPending:{type:Boolean},offline:{type:Boolean}}}static{this.styles=[m,h`
      :host {
        display: block;
        container-type: inline-size;
        container-name: card;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container card (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      /* The card's own content box is the second container, so the CW >= 540
         rules below measure the width the content really has (host width minus
         the padding), as the UI-SPEC layout table does. */
      .content {
        container-type: inline-size;
        container-name: content;
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .group {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .heading,
      .sub-heading,
      .body,
      .note,
      .status,
      .size-note {
        margin: 0;
      }

      .size-note,
      .note,
      .status {
        color: var(--pg-text-2);
      }

      /* Build row: the button auto width and left-aligned, the status line
         beside it from 600 px card width and under it below. */
      .build-row {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
      }

      @container card (min-width: 600px) {
        .build-row {
          flex-direction: row;
          align-items: center;
        }
      }

      .action {
        display: block;
        width: fit-content;
        max-width: 100%;
      }

      /* Full width below 600 px card width. pg-button's host is a block but its
         inner button shrink-wraps, so the host becomes a column flex box and the
         inner button stretches with it. */
      @container card (max-width: 599px) {
        .action {
          display: flex;
          flex-direction: column;
          width: 100%;
        }
      }

      /* Contents table: one grid, rows on a subgrid so the Entries and Size
         columns line up; below CW 540 each row is a two-line block. */
      .table {
        display: grid;
        grid-template-columns: minmax(0, 1fr) auto auto;
        column-gap: 16px;
        min-width: 0;
        font-variant-numeric: tabular-nums;
      }

      .thead,
      .trow {
        display: grid;
        grid-template-columns: subgrid;
        grid-column: 1 / -1;
        padding-block: 8px;
        border-bottom: 1px solid var(--pg-divider);
        overflow-wrap: anywhere;
      }

      .thead {
        color: var(--pg-text-2);
      }

      .cell {
        min-width: 0;
      }

      .sec {
        color: var(--pg-text);
      }

      .size {
        text-align: end;
      }

      .stale-fig .cnt,
      .stale-fig .size {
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

      @container content (max-width: 539px) {
        .table {
          display: block;
        }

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

        .trow {
          display: block;
          padding-block: 8px;
        }

        .trow .sec {
          display: block;
          margin-bottom: 8px;
          font-weight: 500;
        }

        .trow .cnt,
        .trow .size {
          display: inline;
          font-size: 12px;
          color: var(--pg-text-2);
        }

        .trow .cnt::after {
          content: " · ";
          white-space: pre;
        }
      }

      .notices {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .stale-title,
      .stale-line {
        display: block;
      }

      .stale-title {
        font-weight: 500;
      }

      /* Total and SHA-256: term above value (4 px), 8 px between entries, two
         columns from CW 540. */
      .totals {
        display: grid;
        grid-template-columns: minmax(0, 1fr);
        gap: 8px;
        margin: 0;
      }

      @container content (min-width: 540px) {
        .totals {
          grid-template-columns: minmax(0, 1fr) minmax(0, 2fr);
          column-gap: 16px;
        }
      }

      .totals dt {
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }

      .totals dd {
        margin: 4px 0 0;
        overflow-wrap: anywhere;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      /* The one declared non-HA font: the SHA-256 (UI-SPEC Typography). Body
         size and weight, eight groups of eight that wrap at the group
         boundaries (inline-block gives each group a break opportunity without a
         whitespace character, so selection and copy stay 64 characters). */
      .sha {
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        font-size: 14px;
        font-weight: 400;
        line-height: 1.5;
        user-select: all;
      }

      .sha-group {
        display: inline-block;
        margin-inline-end: 8px;
      }

      .sha-block {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
      }

      .download {
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 8px;
      }
    `]}_emit(e,t){this.dispatchEvent(new CustomEvent(e,{detail:t,bubbles:!0,composed:!0}))}_settled(e){return e.build===null?"none":e.stale===null?"ready":"stale"}_building(){let e=this.state;return e?j(e)==="building"||this.statusLine==="building":!1}focusBuild(){let e=this.renderRoot.querySelector("pg-button.build");(e?.shadowRoot?.querySelector("button")??e)?.focus()}_copyBySelection(){let e=this.renderRoot.querySelector(".sha");if(!e)return!1;let t=window.getSelection();if(!t)return!1;let r=document.createRange();r.selectNodeContents(e),t.removeAllRanges(),t.addRange(r);try{return document.execCommand("copy")}catch{return!1}}_count(e,t){let r=i(e,"common.na"),a=t.counts??{};switch(t.id){case"signatures":{let l=[];return Re(a.devices)&&l.push(tt(e,"share.count.devices",a.devices)),Re(a.candidates)&&l.push(tt(e,"share.count.candidates",a.candidates)),l.length>0?l.join(", "):r}case"traces":return Re(a.n)?tt(e,"share.count.runs",a.n):r;case"validation":return Re(a.n)?tt(e,"share.count.results",a.n):r;case"window":return Re(a.n)?tt(e,"share.count.values",a.n):r;default:return Re(a.n)?new Intl.NumberFormat(e).format(a.n):r}}_label(e,t){let r=Gs(t.id);return r==="share.sec.unknown"?i(e,r,{id:t.id}):i(e,r)}_table(e,t,r){let a=t.sections??[];return o`<div class="group">
      <h4 class="sub-heading pg-heading">${i(e,"share.table.heading")}</h4>
      <div
        class="table ${r?"stale-fig":""}"
        role="table"
        aria-describedby=${r?"stale-notice":d}
      >
        <div class="thead pg-term" role="row">
          <span class="cell" role="columnheader">${i(e,"share.col.section")}</span>
          <span class="cell" role="columnheader">${i(e,"share.col.count")}</span>
          <span class="cell size" role="columnheader">${i(e,"share.col.size")}</span>
        </div>
        ${a.map(l=>o`<div class="trow pg-body" role="row">
            <span class="cell sec" role="cell">${this._label(e,l)}</span>
            <span class="cell cnt" role="cell">${this._count(e,l)}</span>
            <span class="cell size" role="cell">${F(e,l.bytes)}</span>
          </div>`)}
      </div>
      <p class="size-note pg-label">${i(e,"share.size_note")}</p>
    </div>`}_shaBlock(e,t,r){let a=i(e,"share.total_value",{size:F(e,r.total_bytes),limit:F(e,t.limit_bytes)});return o`<div class="sha-block">
      <dl class="totals">
        <div>
          <dt class="pg-term">${i(e,"share.total")}</dt>
          <dd class="pg-body">${a}</dd>
        </div>
        <div>
          <dt class="pg-term">${i(e,"share.sha")}</dt>
          <dd class="sha">${js(r.build_id).map(l=>o`<span class="sha-group">${l}</span>`)}</dd>
        </div>
      </dl>
      <pg-button
        variant="text"
        .label=${i(e,"share.sha.copy")}
        .disabled=${this.offline===!0}
        @click=${this._onCopy}
      ></pg-button>
    </div>`}_staleNotice(e,t){let a=`${i(e,Ws(t.stale),{code:t.stale??""})} ${i(e,"share.stale.figures")}`;return o`<pg-notice id="stale-notice"
      ><span class="stale-title">${i(e,"share.stale.title")}</span
      ><span class="stale-line">${a}</span></pg-notice
    >`}render(){let e=this.state;if(!e)return d;let t=j(e);if(t==="empty")return d;let r=this.lang??"en",a=this._building(),l=e.build,c=l!==null&&e.stale!==null,u=(l?.sections??[]).some(R=>R.id==="window"),p=a?fn("building",l!==null,this._settled(e)):fn(t,l!==null,null),f=null;a?f="share.build.status":this.statusLine==="done"&&(f="share.build.done");let y=vn(a?"building":t,this.downloadPending===!0),k=!this.offline&&!a&&!this.downloadPending&&t==="ready";return o`<section class="card"><div class="content">
      <div class="group">
        <h3 class="heading pg-heading">${i(r,"share.preview.heading")}</h3>
        <p class="body pg-body">${i(r,"share.preview.body")}</p>
      </div>
      <div class="build-row">
        <pg-button
          class="action build"
          variant=${p.variant}
          .label=${i(r,p.key)}
          .disabled=${this.offline===!0||a}
          @click=${this._onBuild}
        ></pg-button>
        ${f===null?d:o`<p class="status pg-label" role="status">${i(r,f)}</p>`}
      </div>
      ${l===null?d:this._table(r,l,c)}
      ${l===null?d:o`<div class="notices">
            <pg-notice .label=${i(r,"share.hour_notice")}></pg-notice>
            ${u?o`<pg-notice .label=${i(r,"share.window_note")}></pg-notice>`:d}
          </div>`}
      ${l!==null&&!c?this._shaBlock(r,e,l):d}
      ${l!==null&&c?this._staleNotice(r,e):d}
      <div class="download">
        <pg-button
          class="action"
          variant="filled"
          .label=${i(r,this.downloadPending?"share.dl.pending":"share.dl.cta")}
          .description=${y===null?"":i(r,y)}
          .disabled=${!k}
          @click=${this._onDownload}
        ></pg-button>
        ${t==="ready"&&l!==null?o`<p class="note pg-label">${i(r,"share.dl.note",{file:mt(l.build_id)})}</p>`:d}
      </div>
    </div></section>`}};customElements.get("pg-share-preview-card")||customElements.define("pg-share-preview-card",Lr);var Cr=class extends g{constructor(){super();this._onTickClick=e=>{this._locked()&&e.preventDefault()};this._onTickChange=e=>{let t=e.target;if(this._locked()){t.checked=this._tick;return}this._tick=t.checked};this._onConsent=()=>{this._locked()||this._tick!==!0||this.dispatchEvent(new CustomEvent("pg-share-upload-consent",{bubbles:!0,composed:!0}))};this._onScheduleClick=e=>{this._locked()&&e.preventDefault()};this._onScheduleChange=e=>{let t=e.target;if(this._locked()){t.checked=this.state?.upload.consent?.schedule===!0;return}this.dispatchEvent(new CustomEvent("pg-share-upload-schedule",{detail:{enabled:t.checked},bubbles:!0,composed:!0}))};this._onNow=()=>{if(this._locked())return;let e=this.state;e&&Ge(e,j(e),this.offline!==!0).enabled&&this.dispatchEvent(new CustomEvent("pg-share-upload-now",{bubbles:!0,composed:!0}))};this._onRevoke=()=>{this._locked()||this.dispatchEvent(new CustomEvent("pg-share-upload-revoke",{bubbles:!0,composed:!0}))};this._tick=!1}static{this.properties={lang:{type:String},state:{attribute:!1},pending:{type:Boolean},revokePending:{type:Boolean},nowPending:{type:Boolean},schedulePending:{type:Boolean},offline:{type:Boolean},tz:{type:String},_tick:{state:!0}}}static{this.styles=[m,h`
      :host {
        display: block;
        container-type: inline-size;
        container-name: card;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container card (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      /* The card's own content box is the second container, so the CW >= 540
         rules below measure the width the content really has. */
      .content {
        container-type: inline-size;
        container-name: content;
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .group {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .heading,
      .sub-heading,
      .body,
      .dest,
      .scope {
        margin: 0;
      }

      .body,
      .dest,
      .scope {
        color: var(--pg-text);
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
      }

      .heading:focus-visible {
        outline: 2px solid var(--pg-accent);
        outline-offset: 4px;
      }

      /* The pg-merge-dialog row geometry, unchanged (UI-SPEC S44): a native
         checkbox keeps its semantics and keyboard behaviour, its hit target is
         the 44 px box at the row's start, and the .mark span draws the 18 px box.
         The label wraps the whole row, so the full row stays clickable. */
      .row {
        position: relative;
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        padding: 8px 12px;
        cursor: pointer;
      }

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

      .row input[aria-disabled="true"],
      .row input[aria-disabled="true"] ~ * {
        cursor: not-allowed;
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

      .label {
        min-width: 0;
        overflow-wrap: anywhere;
        color: var(--pg-text);
      }

      /* Auto width and left-aligned; full width below 600 px card width
         (pg-button's host is a block, its inner button shrink-wraps, so the host
         becomes a column flex box and the inner button stretches with it). */
      .action {
        display: block;
        width: fit-content;
        max-width: 100%;
      }

      @container card (max-width: 599px) {
        .action {
          display: flex;
          flex-direction: column;
          width: 100%;
        }
      }

      /* Status block (S47): term above value (4 px) with 8 px between entries,
         two columns from CW 540. Server-provided values wrap anywhere. */
      .status {
        display: grid;
        grid-template-columns: minmax(0, 1fr);
        gap: 8px;
        margin: 0;
      }

      .entry {
        min-width: 0;
      }

      .status dt {
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }

      .status dd {
        margin: 4px 0 0;
        min-width: 0;
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      @container content (min-width: 540px) {
        .status {
          grid-template-columns: minmax(120px, 200px) minmax(0, 1fr);
          column-gap: 16px;
        }

        .entry {
          display: grid;
          grid-template-columns: subgrid;
          grid-column: 1 / -1;
        }

        .status dd {
          margin: 0;
        }
      }

      /* The one declared non-HA font (UI-SPEC Typography): the 8-character
         sharing ID, Body size and weight, selectable in one gesture. */
      .mono {
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        font-size: 14px;
        font-weight: 400;
        line-height: 1.5;
        font-variant-numeric: tabular-nums;
        user-select: all;
      }

      .hint {
        display: block;
        margin-block-start: 4px;
        color: var(--pg-text-2);
      }

      /* The renewal notice (S43 state B): title and body as two blocks, then one
         item per changed code, 4 px apart. Items wrap anywhere; nothing is cut
         and nothing has a fixed height. */
      .renew-title,
      .renew-body {
        display: block;
        overflow-wrap: anywhere;
      }

      .renew-title {
        font-weight: 500;
      }

      .renew-list {
        display: block;
        margin: 8px 0 0;
        padding-inline-start: 20px;
        list-style: disc;
      }

      .renew-list li {
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
      }

      .renew-list li + li {
        margin-top: 4px;
      }

      /* Withdraw consent: the button, its permanent note (the pg-button
         description, 4 px under it) and, in flight, Saving… 4 px below that. */
      .withdraw {
        gap: 4px;
      }

      .saving {
        margin: 0;
        color: var(--pg-text-2);
      }
    `]}_locked(){return this.pending===!0||this.revokePending===!0||this.offline===!0||this.nowPending===!0||this.schedulePending===!0}_formShown(){let e=this.state;if(!e)return!1;let t=ke(e);return t==="off"||t==="renewal"}willUpdate(e){e.has("state")&&!this._formShown()&&(this._tick=!1)}focusHeading(){this.renderRoot.querySelector("h3")?.focus()}updated(){if(this._locked())return;let e=this.renderRoot.querySelector("input.tick");e!==null&&(e.checked=this._tick===!0);let t=this.renderRoot.querySelector("input.schedule");t!==null&&(t.checked=this.state?.upload.consent?.schedule===!0)}_renderForm(e,t,r){let a=t.upload.endpoint_host??i(e,"common.na"),l=this._locked(),c=this._tick===!0,u=this.pending?i(e,"share.upload.saving"):c?"":i(e,"share.upload.consent.reason");return o`<div class="group">
      <p class="dest pg-body">${i(e,"share.upload.dest",{host:a})}</p>
      <p class="scope pg-body">
        ${i(e,t.consent?.window===!0?"share.upload.scope.on":"share.upload.scope.off")}
      </p>
      <label class="row">
        <input
          class="tick"
          type="checkbox"
          .checked=${c}
          aria-disabled=${l?"true":d}
          @click=${this._onTickClick}
          @change=${this._onTickChange}
        />
        <span class="mark" aria-hidden="true"></span>
        <span class="label pg-body">${i(e,"share.upload.tick")}</span>
      </label>
      <pg-button
        class="action"
        variant="outlined"
        .label=${i(e,r?"share.upload.reconsent.cta":"share.upload.consent.cta")}
        .description=${u}
        .disabled=${l||!c}
        @click=${this._onConsent}
      ></pg-button>
    </div>`}_renderValue(e,t){let r=i(e,"common.na");switch(t.value.kind){case"text":return i(e,t.value.key);case"when":return x(t.value.ms,this.tz,e)??r;case"attempt":{let a=x(t.value.ms,this.tz,e)??r,l=i(e,t.value.outcome,{code:t.value.code});return i(e,"share.upload.status.attempt",{when:a,outcome:l})}case"last":return o`${F(e,t.value.bytes)} ·
          <span class="mono">${t.value.sha8??i(e,"common.na")}</span>`;case"count":return String(t.value.n);case"host":return t.value.host??r;case"id":return o`<span class="mono">${t.value.id8}</span>
          <span class="hint pg-label">${i(e,"share.upload.status.id.hint")}</span>`}}_renderStatus(e,t){return o`<div class="group">
      <h4 class="sub-heading pg-heading">${i(e,"share.upload.status.heading")}</h4>
      <dl class="status">
        ${Ys(t).map(r=>o`<div class="entry">
            <dt class="pg-term">${i(e,r.term)}</dt>
            <dd class="pg-body">${this._renderValue(e,r)}</dd>
          </div>`)}
      </dl>
    </div>`}_itemParams(e,t){return t.host===""?{...t,host:i(e,"common.na")}:t}_renderRenewal(e,t){let r=Zs(t.upload,t.consent?.window===!0);return r.length===0?d:o`<pg-notice
      ><span class="renew-title">${i(e,"share.upload.renew.title")}</span
      ><span class="renew-body">${i(e,"share.upload.renew.body")}</span
      ><ul class="renew-list">
        ${r.map(a=>o`<li>${i(e,a.key,this._itemParams(e,a.params))}</li>`)}
      </ul></pg-notice
    >`}_renderNow(e,t){let r=Ge(t,j(t),this.offline!==!0);if(!r.rendered)return d;let a=r.pending||this.nowPending===!0,l=t.upload.endpoint_host??i(e,"common.na"),c=t.build!==null?t.build.build_id.slice(0,8):i(e,"common.na"),u=a?i(e,"share.upload.now.status",{host:l}):r.noteKey!==null?i(e,r.noteKey,{host:l,sha:c}):r.reasonKey!==null?i(e,r.reasonKey):"";return o`<div class="group">
      <pg-button
        class="action"
        variant="outlined"
        .label=${i(e,a?"share.upload.now.pending":"share.upload.now.cta")}
        .description=${u}
        .disabled=${this._locked()||!r.enabled||a}
        @click=${this._onNow}
      ></pg-button>
    </div>`}_renderSchedule(e,t){return o`<div class="group">
      <label class="row">
        <input
          class="schedule"
          type="checkbox"
          aria-describedby="schedule-body"
          .checked=${t.upload.consent?.schedule===!0}
          aria-disabled=${this._locked()?"true":d}
          @click=${this._onScheduleClick}
          @change=${this._onScheduleChange}
        />
        <span class="mark" aria-hidden="true"></span>
        <span class="label pg-body">${i(e,"share.upload.schedule.label")}</span>
      </label>
      <p class="body pg-body" id="schedule-body">${i(e,"share.upload.schedule.body")}</p>
      ${this.schedulePending?o`<p class="saving pg-label">${i(e,"share.upload.saving")}</p>`:d}
    </div>`}_renderWithdraw(e){return o`<div class="group withdraw">
      <pg-button
        class="action"
        variant="outlined"
        .label=${i(e,"share.upload.withdraw.cta")}
        .description=${i(e,"share.upload.withdraw.note")}
        .disabled=${this._locked()}
        @click=${this._onRevoke}
      ></pg-button>
      ${this.revokePending?o`<p class="saving pg-label">${i(e,"share.upload.saving")}</p>`:d}
    </div>`}render(){let e=this.state;if(!e)return d;let t=this.lang??"en",r=ke(e);return o`<section class="card"><div class="content">
      <h3 class="heading pg-heading" tabindex="-1">${i(t,"share.upload.heading")}</h3>
      ${r==="off"?o`<p class="body pg-body">${i(t,"share.upload.off.body")}</p>
            ${this._renderForm(t,e,!1)}`:d}
      ${r==="renewal"?o`${this._renderRenewal(t,e)}
            ${this._renderForm(t,e,!0)}`:d}
      ${r==="off"?d:this._renderStatus(t,e.upload)}
      ${this._renderNow(t,e)}
      ${r==="on"||r==="empty"?this._renderSchedule(t,e):d}
      ${r==="off"?d:this._renderWithdraw(t)}
    </div></section>`}};customElements.get("pg-share-upload-card")||customElements.define("pg-share-upload-card",Cr);var td=[{term:"share.priv.controller.term",value:"share.priv.controller"},{term:"share.priv.purpose.term",value:"share.priv.purpose"},{term:"share.priv.data.term",value:"share.priv.data"},{term:"share.priv.recipient.term",value:"share.priv.recipient"},{term:"share.priv.country.term",value:"share.priv.country"},{term:"share.priv.conn.term",value:"share.priv.conn"},{term:"share.priv.retention.term",value:"share.priv.retention"},{term:"share.priv.rights.term",value:"share.priv.rights"},{term:"share.priv.deletion.term",value:"share.priv.deletion"},{term:"share.priv.basis.term",value:"share.priv.basis"}],Tr=class extends g{static{this.properties={lang:{type:String},state:{attribute:!1}}}static{this.styles=[m,h`
      :host {
        display: block;
        container-type: inline-size;
        container-name: card;
      }

      .card {
        box-sizing: border-box;
        background: var(--pg-surface);
        border: 1px solid var(--pg-divider);
        border-radius: var(--pg-radius);
        padding: 16px;
      }

      @container card (min-width: 600px) {
        .card {
          padding: 24px;
        }
      }

      /* The card's own content box is the second container, so the CW >= 540
         rule below measures the width the content really has. */
      .content {
        container-type: inline-size;
        container-name: content;
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .heading,
      .lead {
        margin: 0;
      }

      .lead {
        color: var(--pg-text);
        overflow-wrap: anywhere;
      }

      /* Term above value (4 px) with 16 px between entries (the values are
         multi-sentence); two columns from CW 540. Nothing has a fixed height and
         nothing is cut: German values wrap. */
      .facts {
        display: grid;
        grid-template-columns: minmax(0, 1fr);
        gap: 16px;
        margin: 0;
      }

      .entry {
        min-width: 0;
      }

      .facts dt {
        color: var(--pg-text-2);
        overflow-wrap: anywhere;
      }

      .value {
        margin: 4px 0 0;
        min-width: 0;
        color: var(--pg-text);
        overflow-wrap: anywhere;
        unicode-bidi: isolate;
      }

      @container content (min-width: 540px) {
        .facts {
          grid-template-columns: minmax(120px, 200px) minmax(0, 1fr);
          column-gap: 16px;
        }

        .entry {
          display: grid;
          grid-template-columns: subgrid;
          grid-column: 1 / -1;
        }

        .value {
          margin: 0;
        }
      }

      /* The privacy link: a standalone block-level line under the list, text
         button geometry (16 px inline padding), 44 px at least, the label wraps
         and the block grows. Never a link inside running text. The words "opens in
         a new tab" in the label are the non-colour cue. */
      .link {
        box-sizing: border-box;
        align-self: flex-start;
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        max-width: 100%;
        padding-inline: 16px;
        border-radius: 8px;
        color: var(--pg-accent);
        font-size: 14px;
        font-weight: 500;
        line-height: 1.5;
        text-decoration: none;
        overflow-wrap: anywhere;
      }

      .link:hover,
      .link:focus-visible {
        text-decoration: underline;
      }

      .link:focus-visible {
        outline: 2px solid var(--pg-accent);
        outline-offset: 4px;
      }

      @media (forced-colors: active) {
        .link {
          text-decoration: underline;
        }
      }
    `]}render(){let n=this.lang??"en",e=i(n,"common.na"),t=xe(je.controllerName)??e,r=xe(je.controllerAddress)??e,a=xe(je.mailbox)??e,l=xe(je.country)??e,c=xe(this.state?.upload.endpoint_host??"")??e,u=i(n,"share.priv.link");return o`<section class="card"><div class="content">
      <h3 class="heading pg-heading">${i(n,"share.priv.heading")}</h3>
      <p class="lead pg-body">${i(n,"share.priv.lead")}</p>
      <dl class="facts">
        ${td.map(p=>o`<div class="entry">
            <dt class="pg-term">${i(n,p.term)}</dt>
            <dd class="value pg-body">
              ${i(n,p.value,{name:t,address:r,mailbox:a,country:l,host:c})}
            </dd>
          </div>`)}
      </dl>
      ${n.startsWith("de")?o`<a
            class="link"
            href="https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.de.md"
            target="_blank"
            rel="noopener noreferrer"
            >${u}</a
          >`:o`<a
            class="link"
            href="https://github.com/hrabbach/ha-powerguesser/blob/main/docs/PRIVACY.md"
            target="_blank"
            rel="noopener noreferrer"
            >${u}</a
          >`}
    </div></section>`}};customElements.get("pg-share-privacy-card")||customElements.define("pg-share-privacy-card",Tr);var nd=["share.included.sig","share.included.traces","share.included.validation","share.included.hour","share.included.phase","share.included.window"],Dr=class extends g{constructor(){super(...arguments);this._onRetry=()=>{this.dispatchEvent(new CustomEvent("pg-share-retry",{bubbles:!0,composed:!0}))}}static{this.properties={lang:{type:String},tz:{type:String},offline:{type:Boolean},loadState:{type:String},state:{attribute:!1},busy:{type:Boolean},consentPending:{type:Boolean},categoryPending:{type:Boolean},downloadPending:{type:Boolean},uploadPending:{type:Boolean},uploadRevokePending:{type:Boolean},uploadNowPending:{type:Boolean},uploadSchedulePending:{type:Boolean},statusLine:{type:String}}}static{this.styles=[m,h`
      :host {
        display: block;
        container-type: inline-size;
        max-width: 720px;
      }

      .page {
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

      .intro {
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .group {
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .title,
      .lead,
      .sub-heading,
      .never {
        margin: 0;
      }

      .included {
        margin: 0;
        padding-inline-start: 20px;
        list-style: disc;
      }

      .included li + li {
        margin-top: 4px;
      }

      .included li,
      .never {
        overflow-wrap: anywhere;
      }

      .state {
        padding: 48px 0;
        text-align: center;
      }

      .state-heading {
        margin: 0;
      }

      .state-body {
        max-width: 40em;
        margin: 8px auto 0;
        color: var(--pg-text-2);
      }

      .skeleton {
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      .skeleton-block {
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .skeleton-intro {
        height: 120px;
      }

      .skeleton-consent {
        height: 64px;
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
    `]}focusCategorySelect(e,t){this.renderRoot.querySelector("pg-share-categories-card")?.focusCategorySelect(e,t)}focusBuild(){this.renderRoot.querySelector("pg-share-preview-card")?.focusBuild()}async focusUploadHeading(){let e=this.renderRoot.querySelector("pg-share-upload-card");await e?.updateComplete,e?.focusHeading()}_renderLoading(e){return o`<div class="skeleton" aria-busy="true">
      <span class="visually-hidden">${i(e,"common.loading")}</span>
      <div class="skeleton-block skeleton-intro" aria-hidden="true"></div>
      <div class="skeleton-block skeleton-consent" aria-hidden="true"></div>
    </div>`}_renderError(e){return o`<section class="state">
      <h2 class="state-heading pg-heading">${i(e,"share.error.heading")}</h2>
      <p class="state-body pg-body">${i(e,"share.error.body")}</p>
      <pg-button
        variant="text"
        .label=${i(e,"error.retry")}
        @click=${this._onRetry}
      ></pg-button>
    </section>`}_renderNotLoaded(e){return o`<section class="state">
      <p class="state-body pg-body">${i(e,"error.not_loaded")}</p>
    </section>`}_renderForbidden(e){return o`<section class="state">
      <h2 class="state-heading pg-heading">${i(e,"forbidden.heading")}</h2>
      <p class="state-body pg-body">${i(e,"share.forbidden.body")}</p>
    </section>`}_renderIntro(e){return o`<section class="card intro">
      <h2 class="title pg-display">${i(e,"share.heading")}</h2>
      <p class="lead pg-body">${i(e,"share.intro")}</p>
      <div class="group">
        <h3 class="sub-heading pg-heading">${i(e,"share.included.heading")}</h3>
        <ul class="included pg-body">
          ${nd.map(t=>o`<li>${i(e,t)}</li>`)}
        </ul>
      </div>
      <p class="never pg-body">${i(e,"share.excluded")}</p>
    </section>`}_renderPopulated(e,t){let r=this.busy===!0||this.loadState==="loading";return o`<div class="page" aria-busy=${r?"true":d}>
      ${this._renderIntro(e)}
      <pg-share-consent-card
        .lang=${e}
        .window=${t.consent?.window===!0}
        .pending=${this.consentPending===!0}
        .offline=${this.offline===!0}
      ></pg-share-consent-card>
      ${t.empty?o`<section class="state">
            <h3 class="state-heading pg-heading">${i(e,"share.empty.heading")}</h3>
            <p class="state-body pg-body">${i(e,"share.empty.body")}</p>
          </section>
          ${ke(t)==="empty"?this._renderUploadCard(e,t):d}`:o`${(t.rows??[]).length>0?o`<pg-share-categories-card
                  .lang=${e}
                  .rows=${t.rows}
                  .pending=${this.categoryPending===!0}
                  .offline=${this.offline===!0}
                ></pg-share-categories-card>`:d}
            <pg-share-preview-card
              .lang=${e}
              .state=${t}
              .statusLine=${this.statusLine??null}
              .downloadPending=${this.downloadPending===!0}
              .offline=${this.offline===!0}
            ></pg-share-preview-card>
            <pg-share-privacy-card
              .lang=${e}
              .state=${t}
            ></pg-share-privacy-card>
            ${this._renderUploadCard(e,t)}`}
    </div>`}_renderUploadCard(e,t){return o`<pg-share-upload-card
      .lang=${e}
      .tz=${this.tz}
      .state=${t}
      .pending=${this.uploadPending===!0}
      .revokePending=${this.uploadRevokePending===!0}
      .offline=${this.offline===!0}
      .nowPending=${this.uploadNowPending===!0}
      .schedulePending=${this.uploadSchedulePending===!0}
    ></pg-share-upload-card>`}render(){let e=this.lang??"en",t=this.loadState??"loading",r=this.state??null;return t==="not_loaded"?this._renderNotLoaded(e):t==="forbidden"?this._renderForbidden(e):r===null?t==="error"?this._renderError(e):this._renderLoading(e):this._renderPopulated(e,r)}};customElements.get("pg-share-tab")||customElements.define("pg-share-tab",Dr);var rd=3e3;function te(s){return s==null?null:s.running_job!==null&&s.running_job!==void 0?s.running_job:s.cancelling===!0?"learning":null}function Pr(s){return s.cancelling===!0?"cancelling":s.running_job==="learning"?"running":s.running_job!==null&&s.running_job!==void 0?"busy":"idle"}var id={prepare:"training.stage.prepare",ask:"training.stage.ask",check:"training.stage.check",save:"training.stage.save",final:"training.stage.final"};function sd(s,n,e){if(s==null)return i(e,"common.na");let t=id[s];return t===void 0?i(e,"common.na"):t==="training.stage.ask"?n==null||!Number.isFinite(n)?i(e,"common.na"):i(e,t,{n}):i(e,t)}function ad(s,n){if(s.cancelling===!0)return i(n,"training.status.cancelling");let e=s.run;return e==null?i(n,"common.na"):sd(e.stage,e.round,n)}function Bt(s,n,e){let t=N(e,s),r=N(e,n);return t===null&&r===null?i(e,"common.na"):i(e,"training.val.of",{used:t??i(e,"common.na"),cap:r??i(e,"common.na")})}function od(s,n,e){return e==null?i(s,"common.na"):e.on===!1?i(s,"training.next.off"):x(e.next_ms,n,s)??i(s,"common.na")}function To(s,n,e){let t=Pr(s);if(t==="running"||t==="cancelling"){let a=s.run;return[{term:"training.row.stage",value:ad(s,n)},{term:"training.row.elapsed",value:a==null?i(n,"common.na"):Ns(a.elapsed_s)??i(n,"common.na")},{term:"training.row.run_in",value:Bt(a==null?null:a.in_tokens,a==null?null:a.in_cap,n)},{term:"training.row.run_out",value:Bt(a==null?null:a.out_tokens,a==null?null:a.out_cap,n)}]}let r=s.month;return[{term:"training.row.status",value:i(n,t==="busy"?"training.status.busy":"training.status.idle")},{term:"training.row.next",value:od(n,e,s.schedule)},{term:"training.row.month_in",value:Bt(r?.in_tokens,r?.in_cap,n)},{term:"training.row.month_out",value:Bt(r?.out_tokens,r?.out_cap,n)}]}var ld={backfill:"training.busy.backfill",bundle:"training.busy.bundle",validation:"training.busy.validation",refit:"training.busy.refit",rescore:"training.busy.rescore",evidence:"training.busy.evidence"};function Do(s){let n=s.running_job;return n==null||n==="learning"?null:ld[n]??"training.busy.unknown"}function Po(s,n){if(n)return null;let e=s?.running_job;return e==null?null:"training.reason.busy"}function Ar(s,n,e){switch(s){case"no_endpoint":return{text:i(e,"training.refused.no_endpoint"),actionLabel:"training.action.llm",target:"settings-llm"};case"no_consent":return{text:i(e,"training.refused.no_consent"),actionLabel:"training.action.consent",target:"settings-consent"};case"cap_reached":return{text:i(e,"training.refused.cap_reached"),actionLabel:"training.action.budget",target:"settings-budget"};case"insufficient_data":{let t=Number(n);return{text:n==null||!Number.isFinite(t)?i(e,"training.refused.insufficient_data.other",{n:i(e,"common.na")}):L(e,"training.refused.insufficient_data",t),actionLabel:null,target:null}}case"interval_assumed":return{text:i(e,"training.refused.interval_assumed"),actionLabel:null,target:null};case"already_running":return{text:i(e,"training.refused.already_running"),actionLabel:null,target:null};default:return{text:i(e,"training.refused.unknown",{code:s??"unknown"}),actionLabel:null,target:null}}}function Ao(s){return s.cancelled?"training.toast.cancelled":s.requested?"training.toast.cancel_requested":"training.toast.nothing_to_cancel"}var dd={success:"training.outcome.success",failed:"training.outcome.failed",capped:"training.outcome.capped",cancelled:"training.outcome.cancelled"};function cd(s){return s==="stopped"||s==="interrupted"||s==="running"?"training.outcome.interrupted":s==null?null:dd[s]??null}function nt(s,n){let e=cd(s);return e===null?i(n,"common.na"):i(n,e)}var ud={schedule:"training.trigger.schedule",button:"training.trigger.button",service:"training.trigger.service",panel:"training.trigger.panel"};function zo(s,n){let e=s==null?void 0:ud[s];return i(n,e??"common.na")}function Vt(s,n){if(s.in_tokens===null||s.out_tokens===null)return{text:i(n,"common.na"),title:null};let e=s.in_tokens+s.out_tokens,t=N(n,e)??i(n,"common.na"),r=N(n,s.in_tokens)??i(n,"common.na"),a=N(n,s.out_tokens)??i(n,"common.na"),l=i(n,s.estimated?"training.tokens.title_est":"training.tokens.title",{in:r,out:a});return{text:s.estimated?`~${t}`:t,title:l}}function Ht(s,n){let e=Us(n,s.cost);if(s.cost===null||s.cost===void 0||!Number.isFinite(s.cost))return{text:e,title:i(n,"training.cost.unset")};let t=i(n,s.estimated?"training.cost.title_est":"training.cost.title");return{text:s.estimated?`~${e}`:e,title:t}}function Kt(s,n,e){if(s.started_ms===null||s.started_ms===void 0)return{text:i(n,"common.na"),title:null};let t=x(s.started_ms,e,n)??i(n,"common.na");if(s.ended_ms===null||s.ended_ms===void 0)return{text:t,title:i(n,"training.when.title_open",{start:t})};let r=x(s.ended_ms,e,n)??i(n,"common.na");return{text:t,title:i(n,"training.when.title",{start:t,end:r})}}function Nt(s,n){if(s.started_ms===null||s.started_ms===void 0||s.ended_ms===null||s.ended_ms===void 0)return i(n,"common.na");let e=(s.ended_ms-s.started_ms)/1e3;return P(e)??i(n,"common.na")}function Mo(s){switch(s){case"failed":return"training.last.note.failed";case"capped":return"training.last.note.capped";case"cancelled":return"training.last.note.cancelled";case"stopped":case"interrupted":case"running":return"training.last.note.interrupted";default:return null}}function pd(s,n){let e=i(s,"common.na");return n.state==="refused"?i(s,bt("refused"),{reason:wt(s,n.reason,n.thresholds)}):n.state==="not_passed"?i(s,bt("not_passed"),{n:n.measured??e}):n.state==="passed"?i(s,bt("passed"),{n:n.measured??e,p:n.passed??e}):i(s,"training.validation.none")}function qo(s,n,e,t){let r=e!==null&&e.generated_ms!==null?i(s,"report.run_at",{when:x(e.generated_ms,n,s)??i(s,"common.na")}):null;if(t!=null){let a=i(s,"training.validation.chip.failed");return e===null||e.state==="none"?{chipText:a,bodyText:i(s,"training.validation.failed_nokeep",{code:t.code}),reportWhen:null,showOpen:!1}:{chipText:a,bodyText:i(s,"training.validation.failed",{code:t.code,when:x(e.generated_ms,n,s)??i(s,"common.na")}),reportWhen:r,showOpen:!0}}return e===null||e.state==="none"?{chipText:i(s,Ze("none")),bodyText:i(s,"training.validation.none"),reportWhen:null,showOpen:!1}:{chipText:i(s,Ze(e.state)),bodyText:pd(s,e),reportWhen:r,showOpen:!0}}function Bo(){let s=0;return{start(){return s+=1},supersede(){s+=1},isCurrent(n){return n===s}}}function Vo(s){let{read:n,setTimeout:e,clearTimeout:t,visible:r,connected:a,onState:l,onEnded:c}=s,u=null,p=null,f=null,_=0,y=!1;function k(){u!==null&&(t(u),u=null)}function R(){k(),u=e(()=>{C()},rd)}function T(){if(y){k();return}if(p===null||te(p)===null||!a()||!r()){k();return}R()}function B(b){let D=te(b);p=b,D!==f&&(f!==null&&c(f),f=D),T()}async function C(){k();let b=_+=1,D;try{D=await n()}catch{b===_&&T();return}b===_&&(l(D),B(D))}return{start(b){y=!1,p=b,f=te(b),T()},update(b){y||(_+=1,B(b))},visibilityChanged(){y||r()&&a()&&p!==null&&te(p)!==null&&C()},stop(){y=!0,_+=1,k()}}}var No=[{legend:"settings.budget.group.run",fields:[{field:"max_tokens_per_call",label:"settings.budget.max_call",decimal:!1},{field:"run_input_tokens",label:"settings.budget.run_in",decimal:!1},{field:"run_output_tokens",label:"settings.budget.run_out",decimal:!1}]},{legend:"settings.budget.group.month",fields:[{field:"month_input_tokens",label:"settings.budget.month_in",decimal:!1},{field:"month_output_tokens",label:"settings.budget.month_out",decimal:!1}]},{legend:"settings.budget.group.price",fields:[{field:"price_input_per_1m",label:"settings.budget.price_in",decimal:!0},{field:"price_output_per_1m",label:"settings.budget.price_out",decimal:!0},{field:"month_cost_limit",label:"settings.budget.limit",decimal:!0}]}],zr=No.flatMap(s=>s.fields),Ut="settings-budget-heading",Ho=s=>`settings-budget-${s}`,Ko=s=>`settings-budget-note-${s}`,Mr=class extends g{constructor(){super(...arguments);this._loadState="loading";this._focusRequest=At({loading:()=>this._loadState==="loading",run:e=>this._runFocus(e)});this._card={values:{},token:"",draft:{},readOnly:{}};this._limits={};this._pending=!1;this._refusal=null;this._onRetry=()=>{this._loadState="loading",this.requestUpdate(),this.refresh()};this._onInput=(e,t)=>{let r=t.target;this._card={...this._card,draft:{...this._card.draft,[e]:r.value}},this._refusal?.kind==="field"&&this._refusal.field===e&&(this._refusal=null),this.requestUpdate()};this._onSave=async()=>{if(this._pending||this.offline===!0||this.hass===void 0||this._loadState!=="ready")return;let e={},t=null;for(let r of zr){let a=Ks(this._card.draft[r.field]??"");if(typeof a=="number"&&Number.isNaN(a)){t=t??r.field;continue}e[r.field]=a}if(t!==null){this._refusal={kind:"field",field:t,key:"settings.err.number",params:{}},this.requestUpdate(),this._focus(`input[data-field="${t}"]`);return}this._pending=!0,this._refusal=null,this.requestUpdate();try{let r=await Rs(this.hass,e,this._card.token);r.ok?(this._applyAnswer(r.state),this._toast("settings.toast.budget_saved"),this._saved()):this._showRefusal(r.refused.code,r.refused.field)}catch(r){this._showRefusal(w(r),null)}finally{this._pending=!1,this.requestUpdate()}};this._onDiscard=()=>{this._card={...this._card,draft:{...this._card.values}},this._refusal=null,this.requestUpdate(),this._focus("#"+Ut)};this._onReload=()=>{this._refusal=null,this.requestUpdate(),this.refresh({force:!0}).then(()=>{this._focus("#"+Ut)})}}static{this.properties={hass:{attribute:!1},lang:{type:String},offline:{type:Boolean}}}static{this.styles=[m,I,V,h`
      .field-row input[type="text"] {
        max-width: 240px;
      }

      /* An in-panel navigation (S81) puts the heading at the top of the viewport,
         leaving 16 px of the previous card visible. No smooth behaviour: the scroll
         is instant, so it is instant under reduced motion too. */
      .heading {
        scroll-margin-top: 16px;
      }
    `]}focusTarget(e){this._focusRequest.request(e)}async _runFocus(e){await this.updateComplete;let t=this.renderRoot.querySelector(`#${Ut}`);if(t!==null){t.scrollIntoView({block:"start"}),t.focus();return}await zt(this.renderRoot)}connectedCallback(){super.connectedCallback(),this.refresh()}disconnectedCallback(){this._focusRequest.drop(),super.disconnectedCallback()}_lang(){return this.lang??"en"}_locked(){return this._pending===!0||this.offline===!0}_dirty(){return G(this._card.draft,this._card.values)}async refresh(e={}){if(this.hass!==void 0){try{let t=await we(this.hass);if(!t.ok){this._fail(t.refused.code),this.requestUpdate(),this._focusRequest.settled();return}this._limits=t.state.limits??{};let r=this._draftFrom(t.state.values),a={values:r,token:t.state.expect.budget,readOnly:{}};this._card=e.force===!0?{values:r,token:a.token,draft:{...r},readOnly:{}}:Z(this._card,a),this._loadState="ready"}catch(t){this._fail(w(t))}this.requestUpdate(),this._focusRequest.settled()}}_fail(e){this._loadState!=="ready"&&(this._loadState=e==="not_loaded"?"not_loaded":"error")}_draftFrom(e){let t=this._lang(),r={};for(let a of zr){let l=e[a.field],c=typeof l=="number"?l:l==null?null:Number(l);r[a.field]=mn(t,c)}return r}_rangeText(e,t){return e.decimal?mn(this._lang(),t):N(this._lang(),t)??String(t)}_rangeFor(e){let t=this._limits[e],r=zr.find(a=>a.field===e);return t===void 0||r===void 0?null:{min:this._rangeText(r,t.min),max:this._rangeText(r,t.max)}}_hint(e,t){let r=this._rangeFor(t.field),a=r===null?"":i(e,"settings.range",{min:r.min,max:r.max}),l=t.field==="month_cost_limit"?i(e,"settings.budget.limit.hint"):t.decimal?i(e,"settings.budget.price.hint"):"";return l===""?a:`${a} ${l}`}_applyAnswer(e){this._limits=e.limits??this._limits;let t=this._draftFrom(e.values);this._card={values:t,token:e.expect.budget,draft:{...t},readOnly:{}}}_showRefusal(e,t){let r=bo(e,t,a=>this._rangeFor(a));if(this._refusal=r,this.requestUpdate(),r.kind==="field"&&r.field!==null){this._focus(`input[data-field="${r.field}"]`);return}if(r.kind==="stale"){this._focusStaleAction();return}r.kind==="banner"&&this._focus(".refusal")}async _focusStaleAction(){await this.updateComplete;let e=this.renderRoot.querySelector(".stale pg-banner");(e?.shadowRoot?.querySelector("button.action")??e)?.focus()}async _focus(e){await this.updateComplete,this.renderRoot.querySelector(e)?.focus()}_toast(e,t){this.dispatchEvent(new CustomEvent("pg-settings-toast",{detail:{key:e,params:t},bubbles:!0,composed:!0}))}_saved(){this.dispatchEvent(new CustomEvent("pg-settings-saved",{detail:{section:"budget"},bubbles:!0,composed:!0}))}_noteText(e,t){return this._refusal?.kind==="field"&&this._refusal.field===t.field?{text:i(e,this._refusal.key,this._refusal.params),error:!0}:{text:this._hint(e,t),error:!1}}_renderField(e,t){let r=this._refusal?.kind==="field"&&this._refusal.field===t.field,a=this._noteText(e,t),l=t.decimal?"decimal":"numeric";return o`<div class="field-row">
      <label class="pg-label" for=${Ho(t.field)}>${i(e,t.label)}</label>
      <input
        type="text"
        id=${Ho(t.field)}
        data-field=${t.field}
        inputmode=${l}
        autocomplete="off"
        .value=${this._card.draft[t.field]??""}
        aria-describedby=${Ko(t.field)}
        aria-invalid=${r?"true":d}
        @input=${c=>this._onInput(t.field,c)}
      />
      <p class=${a.error?"field-error pg-label":"field-hint pg-label"} id=${Ko(t.field)}>
        ${a.text}
      </p>
    </div>`}_renderTrailing(e){let t=this._refusal;return t===null||t.kind==="field"?d:t.kind==="stale"?o`<div class="stale">
        <pg-banner
          variant="danger"
          .text=${i(e,t.key,t.params)}
          .actionLabel=${i(e,"settings.stale.action")}
          @pg-action=${this._onReload}
        ></pg-banner>
      </div>`:o`<div class="refusal" tabindex="-1" role="alert">
      <pg-banner variant="danger" .text=${i(e,t.key,t.params)}></pg-banner>
    </div>`}_renderLoading(e){return o`<section class="card" aria-busy="true">
      <span class="visually-hidden">${i(e,"common.loading")}</span>
      <div class="skeleton" aria-hidden="true" tabindex="-1"></div>
    </section>`}_renderNotLoaded(e){return o`<section class="card state" tabindex="-1">
      <p class="state-body pg-body">${i(e,"error.not_loaded")}</p>
    </section>`}_renderError(e){return o`<section class="card state" tabindex="-1">
      <h3 class="state-heading pg-heading">${i(e,"settings.error.heading")}</h3>
      <p class="state-body pg-body">${i(e,"error.load_body")}</p>
      <pg-button
        variant="text"
        .label=${i(e,"error.retry")}
        @click=${this._onRetry}
      ></pg-button>
    </section>`}render(){let e=this._lang();return this._loadState==="loading"?this._renderLoading(e):this._loadState==="not_loaded"?this._renderNotLoaded(e):this._loadState==="error"?this._renderError(e):o`<section
      class="card"
      aria-busy=${this._pending===!0?"true":d}
    >
      <h3 class="heading pg-heading" id=${Ut} tabindex="-1">
        ${i(e,"settings.budget.heading")}
      </h3>
      <p class="lead pg-body">${i(e,"settings.budget.lead")}</p>
      <fieldset ?disabled=${this._pending===!0}>
        <div class="groups">
          ${No.map(t=>o`<fieldset>
              <legend class="pg-body">${i(e,t.legend)}</legend>
              <div class="fields">
                ${t.fields.map(r=>this._renderField(e,r))}
              </div>
            </fieldset>`)}
        </div>
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending===!0?i(e,"settings.save.pending"):i(e,"settings.budget.cta")}
          .disabled=${this._locked()}
          @click=${this._onSave}
        ></pg-button>
        ${this._dirty()&&this._loadState==="ready"?o`<pg-button
              variant="text"
              .label=${i(e,"settings.discard")}
              .disabled=${this._locked()}
              @click=${this._onDiscard}
            ></pg-button>`:d}
      </div>
      <div class="trailing">${this._renderTrailing(e)}</div>
    </section>`}};customElements.get("pg-settings-budget-card")||customElements.define("pg-settings-budget-card",Mr);var Ot="settings-llm-heading",qr="settings-llm-consent-heading",Br=s=>`settings-llm-${s}`,Uo=s=>`settings-llm-note-${s}`,Oo="settings-llm-key-note",Io="settings-llm-key-label",hd="input[data-key]",gd="input[data-clear-key]",md=".consent-action pg-button",fd=".consent-refusal",vd={status:"idle",code:null,started_ms:null,finished_ms:null},Fo={state:"no_endpoint",endpoint:null,location:null,transport:null,model:null,names:null,estimate:null},_d=["settings.consent.sent.1","settings.consent.sent.2","settings.consent.sent.3","settings.consent.sent.4"],Vr=class extends g{constructor(){super(...arguments);this._loadState="loading";this._focusRequest=At({loading:()=>this._loadState==="loading",run:e=>this._runFocus(e)});this._card={values:{base_url:"",model:""},token:"",draft:{base_url:"",model:""},readOnly:{probe:null,job:vd,api_key_set:!1,consent:Fo}};this._pending=!1;this._refusal=null;this._keyDirty=!1;this._clearKeyChecked=!1;this._typedKeyOnSave=!1;this._retypeKey=!1;this._consentPending=!1;this._consentRefusal=null;this._preview=null;this._previewSeq=0;this._observedRunning=!1;this._handledFinishedMs=null;this._poller=null;this._polling=!1;this._onVisibility=()=>{this._poller?.visibilityChanged()};this._onRetry=()=>{this._loadState="loading",this.requestUpdate(),this.refresh()};this._onInput=(e,t)=>{let r=t.target;this._card={...this._card,draft:{...this._card.draft,[e]:r.value}},this._refusal?.kind==="field"&&this._refusal.field===e&&(this._refusal=null),this.requestUpdate()};this._onKeyInput=e=>{let t=e.target;this._keyDirty=t.value!=="",this.requestUpdate()};this._onFieldChange=(e,t)=>{if(e!=="base_url")return;let r=t.target;this._previewOrigin(r.value)};this._onClearKeyToggle=e=>{this._clearKeyChecked=e.target.checked,this.requestUpdate()};this._onSave=async()=>{if(this._pending||this.offline===!0||this.hass===void 0||this._loadState!=="ready")return;let e=this._keyEl()?.value??"",t=this._clearKeyChecked;this._typedKeyOnSave=e!=="",this._retypeKey=!1,this._clearKey();let r=this._isRemoveState();this._pending=!0,this._refusal=null,this.requestUpdate();try{let a=await Ms(this.hass,{base_url:this._card.draft.base_url,model:this._card.draft.model,token:e,clear_key:t},this._card.token);a.ok?r?(this._applyState(a.state,!0),this._stopPoll(),this._toast("settings.toast.llm_removed"),this._saved()):(this._observedRunning=!0,this._handleState(a.state,!1)):this._showRefusal(a.refused.code,a.refused.field)}catch(a){this._showRefusal(w(a),null)}finally{this._pending=!1,this.requestUpdate()}};this._onDiscard=()=>{this._card={...this._card,draft:{...this._card.values}},this._clearKey(),this._refusal=null,this.requestUpdate(),this._focus("#"+Ot)};this._onReload=()=>{this._refusal=null,this.requestUpdate(),this.refresh({force:!0}).then(()=>{this._focus("#"+Ot)})};this._onGrantConsent=async()=>{if(this._consentDisabled()||this.hass===void 0||this._loadState!=="ready")return;let e=this._card.readOnly.consent;if(!(e===null||e.endpoint===null||e.names===null)){this._consentPending=!0,this._consentRefusal=null,this.requestUpdate();try{let t=await qs(this.hass,e.endpoint,e.names);t.ok?(this._applyState(t.state,!1),this._toast("settings.toast.consent_granted"),await this.updateComplete,this.renderRoot.querySelector(`#${qr}`)?.focus()):t.refused.code==="endpoint_changed"?(this._consentRefusal={kind:"banner",field:null,key:"settings.consent.refused.endpoint_changed",params:{}},await this.refresh(),await this.updateComplete,this.renderRoot.querySelector(fd)?.focus()):this._showRefusal(t.refused.code,t.refused.field)}catch(t){this._showRefusal(w(t),null)}finally{this._consentPending=!1,this.requestUpdate()}}}}static{this.properties={hass:{attribute:!1},lang:{type:String},offline:{type:Boolean}}}static{this.styles=[m,I,V,Ee,h`
      .status {
        margin-block: 16px;
      }

      .status dl {
        display: grid;
        grid-template-columns: auto 1fr;
        gap: 4px 12px;
        margin: 0;
      }

      .status dt {
        color: var(--pg-text-2);
      }

      .status dd {
        margin: 0;
        overflow-wrap: anywhere;
      }

      .mismatch {
        margin-top: 8px;
      }

      .testing {
        margin-top: 8px;
        color: var(--pg-text-2);
      }

      .heading {
        scroll-margin-top: 16px;
      }

      /* The API key label line: the chip sits 8 px after the label (S72). */
      .key-label-row {
        display: flex;
        align-items: center;
        gap: 8px;
      }

      /* The consent block (S73): 24 px margin and padding above a 1 px hairline. */
      .consent-block {
        margin-top: 24px;
        padding-top: 24px;
        border-top: 1px solid var(--pg-divider);
      }

      .consent-block h4 {
        margin: 0;
        scroll-margin-top: 16px;
      }

      .consent-chip {
        margin: 8px 0 0;
      }

      .consent-body,
      .consent-note {
        margin: 8px 0 0;
      }

      .consent-facts {
        display: grid;
        grid-template-columns: auto 1fr;
        gap: 4px 12px;
        margin: 8px 0 0;
      }

      .consent-facts dt {
        color: var(--pg-text-2);
      }

      .consent-facts dd {
        margin: 0;
        overflow-wrap: anywhere;
      }

      .consent-sent {
        margin: 8px 0 0;
        padding-inline-start: 20px;
      }

      .consent-sent li {
        margin-top: 4px;
      }

      .consent-action {
        margin-top: 16px;
      }

      .consent-refusal {
        margin-top: 8px;
      }
    `]}connectedCallback(){super.connectedCallback(),document.addEventListener("visibilitychange",this._onVisibility),this.refresh()}disconnectedCallback(){document.removeEventListener("visibilitychange",this._onVisibility),this._stopPoll(),this._focusRequest.drop(),this._clearKey(),super.disconnectedCallback()}updated(e){e.has("offline")&&this.offline===!0&&this._clearKey()}focusTarget(e){this._focusRequest.request(e)}async _runFocus(e){await this.updateComplete;let t=this.renderRoot.querySelector(`#${Ot}`);if(t===null){await zt(this.renderRoot);return}if(e==="base_url"){t.scrollIntoView({block:"start"}),(this.renderRoot.querySelector(`#${Br("base_url")}`)??t).focus();return}if(e==="grant"){let r=this.renderRoot.querySelector(md);await r?.updateComplete;let a=r?.shadowRoot?.querySelector("button")??null;if(a!==null){a.scrollIntoView({block:"start"}),a.focus();return}let l=this.renderRoot.querySelector(`#${qr}`);(l??t).scrollIntoView({block:"start"}),(l??t).focus();return}t.scrollIntoView({block:"start"}),t.focus()}_lang(){return this.lang??"en"}_locked(){return this._pending===!0||this._jobRunning()||this.offline===!0}_jobRunning(){return this._card.readOnly.job.status==="running"}_dirty(){return this._keyDirty||this._clearKeyChecked||G(this._card.draft,this._card.values)}_isRemoveState(){return this._card.draft.base_url.trim()===""&&this._card.values.base_url!==""}_keyEl(){return this.renderRoot.querySelector(hd)}_clearKeyEl(){return this.renderRoot.querySelector(gd)}_clearKey(){let e=this._keyEl();e!==null&&(e.value="");let t=this._clearKeyEl();t!==null&&(t.checked=!1),this._clearKeyChecked=!1,this._keyDirty=!1}_ensurePoller(){this._poller===null&&(this._poller=ko({read:()=>Oe(this.hass).then(e=>{if(!e.ok)throw new Error("refused");return e.state}),isRunning:e=>e.job.status==="running",setTimeout:(e,t)=>window.setTimeout(e,t),clearTimeout:e=>window.clearTimeout(e),visible:()=>document.visibilityState==="visible",connected:()=>this.hass?.connected===!0,onState:e=>this._handleState(e,!1)}))}_startPoll(){this._polling||(this._polling=!0,this._ensurePoller(),this._poller?.start())}_stopPoll(){this._polling&&(this._polling=!1,this._poller?.stop())}async refresh(e={}){if(this.hass!==void 0){try{let t=await Oe(this.hass);if(!t.ok){this._fail(t.refused.code),this.requestUpdate(),this._focusRequest.settled();return}this._loadState="ready",this._handleState(t.state,e.force===!0)}catch(t){this._fail(w(t))}this.requestUpdate(),this._focusRequest.settled()}}_handleState(e,t){let r=e.job,a=null;r.status==="running"?this._observedRunning=!0:(r.status==="ok"||r.status==="failed")&&this._observedRunning&&r.finished_ms!==this._handledFinishedMs&&(this._handledFinishedMs=r.finished_ms,this._observedRunning=!1,a=r.status==="ok"?"ok":"failed"),this._applyState(e,t||a==="ok"),a==="ok"?(this._toast("settings.toast.llm_saved"),this._saved()):a==="failed"&&(this._retypeKey=this._typedKeyOnSave,this._showRefusalView(yo(r.code??"cannot_connect"))),r.status==="running"?this._startPoll():this._stopPoll(),this.requestUpdate()}_applyState(e,t){let r={values:{base_url:e.base_url??"",model:e.model??""},token:e.expect,readOnly:{probe:e.probe,job:e.job,api_key_set:e.llm_api_key_set,consent:e.consent}};this._card=t===!0?{values:r.values,token:r.token,draft:{...r.values},readOnly:r.readOnly}:Z(this._card,r)}_fail(e){this._loadState!=="ready"&&(this._loadState=e==="not_loaded"?"not_loaded":"error")}async _previewOrigin(e){let t=this._previewSeq+=1;try{let r=await pt(this.hass,{base_url:e});if(t!==this._previewSeq)return;this._preview=r.ok?r.state:null}catch{if(t!==this._previewSeq)return;this._preview=null}this.requestUpdate()}_consentAgainNotice(){let e=this._card.draft.base_url.trim(),t=this._card.values.base_url.trim();return e===t?!1:Ct(this._card.readOnly.consent.state,this._preview)}_showRefusal(e,t){this._showRefusalView(W(e,t))}_showRefusalView(e){if(this._refusal=e,this.requestUpdate(),e.kind==="field"&&e.field!==null){this._focus(`input[data-field="${e.field}"]`);return}if(e.kind==="stale"){this._clearKey(),this._focusStaleAction();return}e.kind==="banner"&&this._focus(".refusal")}async _focus(e){await this.updateComplete,this.renderRoot.querySelector(e)?.focus()}async _focusStaleAction(){await this.updateComplete;let e=this.renderRoot.querySelector(".stale pg-banner");(e?.shadowRoot?.querySelector("button.action")??e)?.focus()}_toast(e,t){this.dispatchEvent(new CustomEvent("pg-settings-toast",{detail:{key:e,params:t},bubbles:!0,composed:!0}))}_saved(){this.dispatchEvent(new CustomEvent("pg-settings-saved",{detail:{section:"llm"},bubbles:!0,composed:!0}))}_note(e,t,r){return this._refusal?.kind==="field"&&this._refusal.field===t?{text:i(e,this._refusal.key,this._refusal.params),error:!0}:{text:i(e,r),error:!1}}_renderTextField(e,t,r,a){let l=this._refusal?.kind==="field"&&this._refusal.field===t,c=this._note(e,t,a),u=t==="base_url";return o`<div class="field-row">
      <label class="pg-label" for=${Br(t)}>${i(e,r)}</label>
      <input
        type="text"
        id=${Br(t)}
        data-field=${t}
        inputmode=${u?"url":"text"}
        autocomplete="off"
        autocapitalize="off"
        autocorrect="off"
        spellcheck="false"
        .value=${this._card.draft[t]??""}
        aria-describedby=${Uo(t)}
        aria-invalid=${l?"true":d}
        @input=${p=>this._onInput(t,p)}
        @change=${p=>this._onFieldChange(t,p)}
      />
      <p class=${c.error?"field-error pg-label":"field-hint pg-label"} id=${Uo(t)}>
        ${c.text}
      </p>
      ${u&&this._consentAgainNotice()?o`<pg-notice
            class="consent-again"
            .label=${i(e,"settings.llm.consent_again_origin")}
          ></pg-notice>`:d}
    </div>`}_renderKeyField(e){let r=this._card.readOnly.api_key_set===!0?"settings.llm.key.set":"settings.llm.key.not_set";return o`<div class="field-row">
      <span class="key-label-row">
        <label class="pg-label" id=${Io}>${i(e,"settings.llm.key")}</label>
        <pg-chip .label=${i(e,r)}></pg-chip>
      </span>
      <input
        type="password"
        data-key
        autocomplete="new-password"
        autocapitalize="off"
        autocorrect="off"
        spellcheck="false"
        data-lpignore="true"
        data-1p-ignore
        aria-labelledby=${Io}
        aria-describedby=${Oo}
        @input=${this._onKeyInput}
      />
      <p class="field-hint pg-label" id=${Oo}>${i(e,"settings.llm.key.hint")}</p>
    </div>`}_renderStatus(e,t){let r=this.hass?.config?.time_zone??"UTC",a=this._card.values.base_url,l=t.probe?.probed_at_ms!=null?x(t.probe.probed_at_ms,r,e)??i(e,"common.na"):i(e,"settings.llm.untested");return o`<div class="status">
      <dl>
        <dt class="pg-term">${i(e,"settings.llm.row.endpoint")}</dt>
        <dd class="pg-body">${a===""?i(e,"settings.llm.none"):a}</dd>
        <dt class="pg-term">${i(e,"settings.llm.row.tested")}</dt>
        <dd class="pg-body">${l}</dd>
      </dl>
      ${t.probe?.model_mismatch===!0?o`<p class="mismatch pg-body">
            ${i(e,"settings.llm.model_mismatch",{model:t.probe.model_returned??i(e,"common.na")})}
          </p>`:d}
    </div>`}_renderKeyClearRow(e){return this._card.readOnly.api_key_set!==!0?d:o`<div class="check-group">
      <label class="check-row">
        <input
          type="checkbox"
          data-clear-key
          .checked=${this._clearKeyChecked}
          aria-describedby="settings-llm-clear-key-hint"
          @change=${this._onClearKeyToggle}
        />
        <span class="mark" aria-hidden="true"></span>
        <span class="check-label pg-body">${i(e,"settings.llm.clear_key")}</span>
      </label>
      <p class="check-desc pg-label" id="settings-llm-clear-key-hint">
        ${i(e,"settings.llm.clear_key.hint")}
      </p>
    </div>`}_consentDisabled(){return this._consentPending===!0||this.offline===!0||this._dirty()}_consentDescription(e){return this._dirty()?i(e,"settings.consent.dirty_reason"):""}_renderConsentChip(e,t){return o`<p class="consent-chip">
      <pg-chip .label=${i(e,t)}></pg-chip>
    </p>`}_renderConsentFacts(e,t){let r=t.location==="local"?i(e,"settings.consent.local"):i(e,"settings.consent.remote"),a=t.transport==="https"?i(e,"settings.consent.https"):i(e,"settings.consent.http"),l=t.names===!0?i(e,"settings.consent.names_in"):i(e,"settings.consent.names_out");return o`<dl class="consent-facts">
      <dt class="pg-term">${i(e,"settings.consent.row.endpoint")}</dt>
      <dd class="pg-body">${t.endpoint??i(e,"common.na")}</dd>
      <dt class="pg-term">${i(e,"settings.consent.row.location")}</dt>
      <dd class="pg-body">${r}</dd>
      <dt class="pg-term">${i(e,"settings.consent.row.transport")}</dt>
      <dd class="pg-body">${a}</dd>
      <dt class="pg-term">${i(e,"settings.consent.row.model")}</dt>
      <dd class="pg-body">${t.model?t.model:i(e,"common.na")}</dd>
      <dt class="pg-term">${i(e,"settings.consent.row.names")}</dt>
      <dd class="pg-body">${l}</dd>
      ${t.estimate===null?d:o`<dt class="pg-term">${i(e,"settings.consent.row.size")}</dt>
            <dd class="pg-body">
              ${i(e,"settings.consent.size",{bytes:t.estimate.bytes,tokens:t.estimate.tokens})}
            </dd>`}
    </dl>`}_renderConsent(e){let t=this._card.readOnly.consent??Fo,r=o`<h4 class="consent-heading pg-heading" id=${qr} tabindex="-1">
      ${i(e,"settings.consent.heading")}
    </h4>`,a=t.state==="no_endpoint"?o`<p class="consent-body pg-body">${i(e,"settings.consent.none")}</p>`:t.state==="granted"?o`${this._renderConsentChip(e,"settings.consent.chip.granted")}
            <p class="consent-body pg-body">${i(e,"settings.consent.granted")}</p>
            ${this._renderConsentFacts(e,t)}`:o`${this._renderConsentChip(e,"settings.consent.chip.needed")}
            <p class="consent-body pg-body">${i(e,"settings.consent.lead")}</p>
            ${this._renderConsentFacts(e,t)}
            <ul class="consent-sent">
              ${_d.map(l=>o`<li class="pg-body">${i(e,l)}</li>`)}
            </ul>
            <p class="consent-body pg-body">${i(e,"settings.consent.not_sent")}</p>
            <p class="consent-body pg-body">${i(e,"settings.consent.masked")}</p>
            <p class="consent-body pg-body">${i(e,"settings.consent.provider")}</p>
            <p class="consent-note pg-label">${i(e,"settings.consent.ask_again")}</p>
            <div class="consent-action">
              <pg-button
                variant="outlined"
                .label=${this._consentPending===!0?i(e,"settings.consent.pending"):i(e,"settings.consent.grant")}
                .disabled=${this._consentDisabled()}
                .description=${this._consentDescription(e)}
                @click=${this._onGrantConsent}
              ></pg-button>
            </div>`;return o`<div class="consent-block">
      ${r}
      ${a}
      ${this._renderConsentRefusal(e)}
    </div>`}_renderConsentRefusal(e){let t=this._consentRefusal;return t===null?d:o`<div class="consent-refusal" tabindex="-1" role="alert">
      <pg-banner variant="danger" .text=${i(e,t.key,t.params)}></pg-banner>
    </div>`}_renderTrailing(e){let t=this._refusal;if(t===null||t.kind==="field")return this._card.readOnly.job.status==="running"?o`<p class="testing pg-body" role="status" aria-live="polite">
          ${i(e,"settings.llm.testing")}
        </p>`:d;if(t.kind==="stale")return o`<div class="stale">
        <pg-banner
          variant="danger"
          .text=${`${i(e,t.key,t.params)} ${i(e,"settings.stale_key")}`}
          .actionLabel=${i(e,"settings.stale.action")}
          @pg-action=${this._onReload}
        ></pg-banner>
      </div>`;let r=this._retypeKey?`${i(e,t.key,t.params)} ${i(e,"settings.llm.retype_key")}`:i(e,t.key,t.params);return o`<div class="refusal" tabindex="-1" role="alert">
      <pg-banner variant="danger" .text=${r}></pg-banner>
    </div>`}_renderLoading(e){return o`<section class="card" aria-busy="true">
      <span class="visually-hidden">${i(e,"common.loading")}</span>
      <div class="skeleton" aria-hidden="true" tabindex="-1"></div>
    </section>`}_renderNotLoaded(e){return o`<section class="card state" tabindex="-1">
      <p class="state-body pg-body">${i(e,"error.not_loaded")}</p>
    </section>`}_renderError(e){return o`<section class="card state" tabindex="-1">
      <h3 class="state-heading pg-heading">${i(e,"settings.error.heading")}</h3>
      <p class="state-body pg-body">${i(e,"error.load_body")}</p>
      <pg-button
        variant="text"
        .label=${i(e,"error.retry")}
        @click=${this._onRetry}
      ></pg-button>
    </section>`}render(){let e=this._lang();return this._loadState==="loading"?this._renderLoading(e):this._loadState==="not_loaded"?this._renderNotLoaded(e):this._loadState==="error"?this._renderError(e):o`<section
      class="card"
      aria-busy=${this._pending===!0?"true":d}
    >
      <h3 class="heading pg-heading" id=${Ot} tabindex="-1">
        ${i(e,"settings.llm.heading")}
      </h3>
      <p class="lead pg-body">${i(e,"settings.llm.lead")}</p>
      ${this._renderStatus(e,this._card.readOnly)}
      <fieldset ?disabled=${this._pending===!0||this._jobRunning()}>
        <div class="fields">
          ${this._renderTextField(e,"base_url","settings.llm.base_url","settings.llm.base_url.hint")}
          ${this._isRemoveState()?o`<pg-notice
                class="remove-notice"
                .label=${i(e,"settings.llm.remove_notice")}
              ></pg-notice>`:d}
          ${this._renderTextField(e,"model","settings.llm.model","settings.llm.model.hint")}
          ${this._renderKeyField(e)}
          ${this._renderKeyClearRow(e)}
        </div>
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending===!0||this._jobRunning()?i(e,this._isRemoveState()?"settings.llm.pending_remove":"settings.llm.pending"):i(e,this._isRemoveState()?"settings.llm.cta_remove":"settings.llm.cta")}
          .disabled=${this._locked()}
          @click=${this._onSave}
        ></pg-button>
        ${this._dirty()&&this._loadState==="ready"?o`<pg-button
              variant="text"
              .label=${i(e,"settings.discard")}
              .disabled=${this._locked()}
              @click=${this._onDiscard}
            ></pg-button>`:d}
      </div>
      <div class="trailing">${this._renderTrailing(e)}</div>
      ${this._renderConsent(e)}
    </section>`}};customElements.get("pg-settings-llm-card")||customElements.define("pg-settings-llm-card",Vr);var bd=[{field:"share_entity_names",label:"settings.options.names",desc:"settings.options.names.desc",consent:!0},{field:"truncation_guard",label:"settings.options.guard",desc:"settings.options.guard.desc",consent:!1},{field:"validate_after_learning",label:"settings.options.validate",desc:"settings.options.validate.desc",consent:!1}],Wo={share_entity_names:!1,truncation_guard:!0,validate_after_learning:!1},Hr="settings-options-heading",Kr=class extends g{constructor(){super(...arguments);this._loadState="loading";this._card={values:{...Wo},token:"",draft:{...Wo},readOnly:{}};this._pending=!1;this._refusal=null;this._preview=null;this._previewSeq=0;this._consentState=null;this._onRetry=()=>{this._loadState="loading",this.requestUpdate(),this.refresh()};this._onToggle=(e,t)=>{let r=t.target;this._card={...this._card,draft:{...this._card.draft,[e]:r.checked}},this._refusal?.kind==="field"&&this._refusal.field===e&&(this._refusal=null),e==="share_entity_names"&&this._previewNames(r.checked),this.requestUpdate()};this._onSave=async()=>{if(!(this._pending||this.offline===!0||this.hass===void 0||this._loadState!=="ready")){this._pending=!0,this._refusal=null,this.requestUpdate();try{let e=await Es(this.hass,{share_entity_names:this._card.draft.share_entity_names===!0,truncation_guard:this._card.draft.truncation_guard===!0,validate_after_learning:this._card.draft.validate_after_learning===!0},this._card.token);e.ok?(this._applyAnswer(e.state),this._toast("settings.toast.options_saved"),this._saved()):this._showRefusal(e.refused.code,e.refused.field)}catch(e){this._showRefusal(w(e),null)}finally{this._pending=!1,this.requestUpdate()}}};this._onDiscard=()=>{this._card={...this._card,draft:{...this._card.values}},this._refusal=null,this.requestUpdate(),this._focus("#"+Hr)};this._onReload=()=>{this._refusal=null,this.requestUpdate(),this.refresh({force:!0}).then(()=>{this._focus("#"+Hr)})}}static{this.properties={hass:{attribute:!1},lang:{type:String},offline:{type:Boolean}}}static{this.styles=[m,I,Ee]}connectedCallback(){super.connectedCallback(),this.refresh()}_lang(){return this.lang??"en"}_locked(){return this._pending===!0||this.offline===!0}_dirty(){return G(this._card.draft,this._card.values)}async refresh(e={}){if(this.hass!==void 0){try{let t=await we(this.hass);if(!t.ok){this._fail(t.refused.code),this.requestUpdate();return}let r={values:{...t.state.values},token:t.state.expect.options,readOnly:{}};this._card=e.force===!0?{values:r.values,token:r.token,draft:{...r.values},readOnly:{}}:Z(this._card,r),this._loadState="ready"}catch(t){this._fail(w(t))}await this._readConsentState(),this.requestUpdate()}}async _readConsentState(){if(this.hass!==void 0)try{let e=await Oe(this.hass);e.ok&&(this._consentState=e.state.consent.state)}catch{}}_fail(e){this._loadState!=="ready"&&(this._loadState=e==="not_loaded"?"not_loaded":"error")}async _previewNames(e){let t=this._previewSeq+=1;try{let r=await pt(this.hass,{share_names:e});if(t!==this._previewSeq)return;this._preview=r.ok?r.state:null}catch{if(t!==this._previewSeq)return;this._preview=null}this.requestUpdate()}_draftChanged(e){return this._card.draft[e]!==this._card.values[e]}_applyAnswer(e){let t={...e.values};this._card={values:t,token:e.expect.options,draft:{...t},readOnly:{}},this._preview=null,this._readConsentState()}_showRefusal(e,t){let r=W(e,t);if(this._refusal=r,this.requestUpdate(),r.kind==="field"&&r.field!==null){this._focus(`input[data-field="${r.field}"]`);return}if(r.kind==="stale"){this._focusStaleAction();return}r.kind==="banner"&&this._focus(".refusal")}async _focusStaleAction(){await this.updateComplete;let e=this.renderRoot.querySelector(".stale pg-banner");(e?.shadowRoot?.querySelector("button.action")??e)?.focus()}async _focus(e){await this.updateComplete,this.renderRoot.querySelector(e)?.focus()}_toast(e,t){this.dispatchEvent(new CustomEvent("pg-settings-toast",{detail:{key:e,params:t},bubbles:!0,composed:!0}))}_saved(){this.dispatchEvent(new CustomEvent("pg-settings-saved",{detail:{section:"options"},bubbles:!0,composed:!0}))}_renderFieldError(e,t){return this._refusal?.kind!=="field"||this._refusal.field!==t?d:o`<p class="field-error pg-label" role="alert">
      ${i(e,this._refusal.key,this._refusal.params)}
    </p>`}_renderConsentAgain(e){return this._draftChanged("share_entity_names")?this._consentState===null?d:Ct(this._consentState,this._preview)?o`<pg-notice
      class="consent-again"
      .label=${i(e,"settings.options.consent_again")}
    ></pg-notice>`:d:d}_renderRow(e,t){let r=t.consent?"check-desc pg-body body-text":"check-desc pg-label",a=`opt-desc-${t.field}`,l=this._refusal?.kind==="field"&&this._refusal.field===t.field;return o`<div class="check-group">
      <label class="check-row">
        <input
          type="checkbox"
          data-field=${t.field}
          .checked=${this._card.draft[t.field]===!0}
          aria-describedby=${a}
          aria-invalid=${l?"true":d}
          @change=${c=>this._onToggle(t.field,c)}
        />
        <span class="mark" aria-hidden="true"></span>
        <span class="check-label pg-body">${i(e,t.label)}</span>
      </label>
      <p class=${r} id=${a}>${i(e,t.desc)}</p>
      ${t.consent?this._renderConsentAgain(e):d}
      ${this._renderFieldError(e,t.field)}
    </div>`}_renderTrailing(e){let t=this._refusal;return t===null||t.kind==="field"?d:t.kind==="stale"?o`<div class="stale">
        <pg-banner
          variant="danger"
          .text=${i(e,t.key,t.params)}
          .actionLabel=${i(e,"settings.stale.action")}
          @pg-action=${this._onReload}
        ></pg-banner>
      </div>`:o`<div class="refusal" tabindex="-1" role="alert">
      <pg-banner
        variant="danger"
        .text=${i(e,t.key,t.params)}
      ></pg-banner>
    </div>`}_renderLoading(e){return o`<section class="card" aria-busy="true">
      <span class="visually-hidden">${i(e,"common.loading")}</span>
      <div class="skeleton" aria-hidden="true"></div>
    </section>`}_renderNotLoaded(e){return o`<section class="card state">
      <p class="state-body pg-body">${i(e,"error.not_loaded")}</p>
    </section>`}_renderError(e){return o`<section class="card state">
      <h3 class="state-heading pg-heading">
        ${i(e,"settings.error.heading")}
      </h3>
      <p class="state-body pg-body">${i(e,"error.load_body")}</p>
      <pg-button
        variant="text"
        .label=${i(e,"error.retry")}
        @click=${this._onRetry}
      ></pg-button>
    </section>`}render(){let e=this._lang();return this._loadState==="loading"?this._renderLoading(e):this._loadState==="not_loaded"?this._renderNotLoaded(e):this._loadState==="error"?this._renderError(e):o`<section
      class="card"
      aria-busy=${this._pending===!0?"true":d}
    >
      <h3 class="heading pg-heading" id=${Hr} tabindex="-1">
        ${i(e,"settings.options.heading")}
      </h3>
      <fieldset ?disabled=${this._pending===!0}>
        <div class="fields">
          ${bd.map(t=>this._renderRow(e,t))}
        </div>
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending===!0?i(e,"settings.save.pending"):i(e,"settings.options.cta")}
          .disabled=${this._locked()}
          @click=${this._onSave}
        ></pg-button>
        ${this._dirty()&&this._loadState==="ready"?o`<pg-button
              variant="text"
              .label=${i(e,"settings.discard")}
              .disabled=${this._locked()}
              @click=${this._onDiscard}
            ></pg-button>`:d}
      </div>
      <div class="trailing">${this._renderTrailing(e)}</div>
    </section>`}};customElements.get("pg-settings-options-card")||customElements.define("pg-settings-options-card",Kr);var wd=["mon","tue","wed","thu","fri","sat","sun"],yd=["off","weekly"],Nr="settings-schedule-heading",Go="settings-schedule-mode",jo="settings-schedule-weekday",Zo="settings-schedule-time";function kd(s){let n=typeof s=="string"?s:"",e=/^\d{1,2}:\d{2}/.exec(n);return e===null?"":e[0].padStart(5,"0")}function xd(s,n){return new Intl.DateTimeFormat(s,{weekday:"long",timeZone:"UTC"}).format(new Date(Date.UTC(2024,0,1+n)))}var Ur=class extends g{constructor(){super(...arguments);this._loadState="loading";this._card={values:{schedule:"off",schedule_weekday:"sun",schedule_time:""},token:"",draft:{schedule:"off",schedule_weekday:"sun",schedule_time:""},readOnly:{}};this._pending=!1;this._refusal=null;this._onRetry=()=>{this._loadState="loading",this.requestUpdate(),this.refresh()};this._onField=(e,t)=>{let r=t.target;this._card={...this._card,draft:{...this._card.draft,[e]:r.value}},this._refusal?.kind==="field"&&this._refusal.field===e&&(this._refusal=null),this.requestUpdate()};this._onSave=async()=>{if(!(this._pending||this.offline===!0||this.hass===void 0||this._loadState!=="ready")){this._pending=!0,this._refusal=null,this.requestUpdate();try{let e=this._card.draft,t=await Ls(this.hass,{schedule:e.schedule,schedule_weekday:e.schedule_weekday,schedule_time:`${e.schedule_time}:00`},this._card.token);t.ok?(this._applyAnswer(t.state),this._toast("settings.toast.schedule_saved"),this._saved()):this._showRefusal(t.refused.code,t.refused.field)}catch(e){this._showRefusal(w(e),null)}finally{this._pending=!1,this.requestUpdate()}}};this._onDiscard=()=>{this._card={...this._card,draft:{...this._card.values}},this._refusal=null,this.requestUpdate(),this._focus("#"+Nr)};this._onReload=()=>{this._refusal=null,this.requestUpdate(),this.refresh({force:!0}).then(()=>{this._focus("#"+Nr)})}}static{this.properties={hass:{attribute:!1},lang:{type:String},offline:{type:Boolean}}}static{this.styles=[m,I,V]}connectedCallback(){super.connectedCallback(),this.refresh()}_lang(){return this.lang??"en"}_tz(){return this.hass?.config?.time_zone??"UTC"}_locked(){return this._pending===!0||this.offline===!0}_dirty(){return G(this._card.draft,this._card.values)}async refresh(e={}){if(this.hass!==void 0){try{let t=await we(this.hass);if(!t.ok){this._fail(t.refused.code),this.requestUpdate();return}let r=this._draftFrom(t.state.values),a={values:r,token:t.state.expect.schedule,readOnly:{}};this._card=e.force===!0?{values:r,token:a.token,draft:{...r},readOnly:{}}:Z(this._card,a),this._loadState="ready"}catch(t){this._fail(w(t))}this.requestUpdate()}}_fail(e){this._loadState!=="ready"&&(this._loadState=e==="not_loaded"?"not_loaded":"error")}_draftFrom(e){return{schedule:typeof e.schedule=="string"?e.schedule:"off",schedule_weekday:typeof e.schedule_weekday=="string"?e.schedule_weekday:"sun",schedule_time:kd(e.schedule_time)}}_applyAnswer(e){let t=this._draftFrom(e.values);this._card={values:t,token:e.expect.schedule,draft:{...t},readOnly:{}}}_showRefusal(e,t){let r=wo(e,t);if(this._refusal=r,this.requestUpdate(),r.kind==="field"&&r.field!==null){this._focus(`[data-field="${r.field}"]`);return}if(r.kind==="stale"){this._focusStaleAction();return}r.kind==="banner"&&this._focus(".refusal")}async _focusStaleAction(){await this.updateComplete;let e=this.renderRoot.querySelector(".stale pg-banner");(e?.shadowRoot?.querySelector("button.action")??e)?.focus()}async _focus(e){await this.updateComplete,this.renderRoot.querySelector(e)?.focus()}_toast(e,t){this.dispatchEvent(new CustomEvent("pg-settings-toast",{detail:{key:e,params:t},bubbles:!0,composed:!0}))}_saved(){this.dispatchEvent(new CustomEvent("pg-settings-saved",{detail:{section:"schedule"},bubbles:!0,composed:!0}))}_note(e,t,r){return this._refusal?.kind==="field"&&this._refusal.field===t?{text:i(e,this._refusal.key,this._refusal.params),error:!0}:{text:r,error:!1}}_renderTrailing(e){let t=this._refusal;return t===null||t.kind==="field"?d:t.kind==="stale"?o`<div class="stale">
        <pg-banner
          variant="danger"
          .text=${i(e,t.key,t.params)}
          .actionLabel=${i(e,"settings.stale.action")}
          @pg-action=${this._onReload}
        ></pg-banner>
      </div>`:o`<div class="refusal" tabindex="-1" role="alert">
      <pg-banner variant="danger" .text=${i(e,t.key,t.params)}></pg-banner>
    </div>`}_renderLoading(e){return o`<section class="card" aria-busy="true">
      <span class="visually-hidden">${i(e,"common.loading")}</span>
      <div class="skeleton" aria-hidden="true"></div>
    </section>`}_renderNotLoaded(e){return o`<section class="card state" tabindex="-1">
      <p class="state-body pg-body">${i(e,"error.not_loaded")}</p>
    </section>`}_renderError(e){return o`<section class="card state" tabindex="-1">
      <h3 class="state-heading pg-heading">${i(e,"settings.error.heading")}</h3>
      <p class="state-body pg-body">${i(e,"error.load_body")}</p>
      <pg-button
        variant="text"
        .label=${i(e,"error.retry")}
        @click=${this._onRetry}
      ></pg-button>
    </section>`}_renderMode(e){let t=this._note(e,"schedule",""),r=this._refusal?.kind==="field"&&this._refusal.field==="schedule";return o`<div class="field-row">
      <label class="pg-label" for=${Go}>${i(e,"settings.schedule.mode")}</label>
      <select
        id=${Go}
        data-field="schedule"
        aria-invalid=${r?"true":d}
        @change=${a=>this._onField("schedule",a)}
      >
        ${yd.map(a=>o`<option
            value=${a}
            ?selected=${this._card.draft.schedule===a}
          >
            ${i(e,a==="off"?"settings.schedule.off":"settings.schedule.weekly")}
          </option>`)}
      </select>
      ${t.error?o`<p class="field-error pg-label">${t.text}</p>`:d}
    </div>`}_renderWeekday(e){let t=this._note(e,"schedule_weekday",i(e,"settings.schedule.when_hint")),r=this._refusal?.kind==="field"&&this._refusal.field==="schedule_weekday";return o`<div class="field-row">
      <label class="pg-label" for=${jo}>${i(e,"settings.schedule.weekday")}</label>
      <select
        id=${jo}
        data-field="schedule_weekday"
        aria-describedby="settings-schedule-weekday-note"
        aria-invalid=${r?"true":d}
        @change=${a=>this._onField("schedule_weekday",a)}
      >
        ${wd.map((a,l)=>o`<option
            value=${a}
            ?selected=${this._card.draft.schedule_weekday===a}
          >
            ${xd(e,l)}
          </option>`)}
      </select>
      <p
        class=${t.error?"field-error pg-label":"field-hint pg-label"}
        id="settings-schedule-weekday-note"
      >
        ${t.text}
      </p>
    </div>`}_renderTime(e){let t=i(e,"settings.schedule.tz_hint",{tz:this._tz()}),r=this._note(e,"schedule_time",t),a=this._refusal?.kind==="field"&&this._refusal.field==="schedule_time";return o`<div class="field-row">
      <label class="pg-label" for=${Zo}>${i(e,"settings.schedule.time")}</label>
      <input
        type="time"
        id=${Zo}
        data-field="schedule_time"
        autocomplete="off"
        .value=${this._card.draft.schedule_time}
        aria-describedby="settings-schedule-time-note"
        aria-invalid=${a?"true":d}
        @input=${l=>this._onField("schedule_time",l)}
      />
      <p
        class=${r.error?"field-error pg-label":"field-hint pg-label"}
        id="settings-schedule-time-note"
      >
        ${r.text}
      </p>
    </div>`}render(){let e=this._lang();return this._loadState==="loading"?this._renderLoading(e):this._loadState==="not_loaded"?this._renderNotLoaded(e):this._loadState==="error"?this._renderError(e):o`<section
      class="card"
      aria-busy=${this._pending===!0?"true":d}
    >
      <h3 class="heading pg-heading" id=${Nr} tabindex="-1">
        ${i(e,"settings.schedule.heading")}
      </h3>
      <p class="lead pg-body">${i(e,"settings.schedule.lead")}</p>
      <fieldset ?disabled=${this._pending===!0}>
        <div class="fields">
          ${this._renderMode(e)} ${this._renderWeekday(e)} ${this._renderTime(e)}
        </div>
      </fieldset>
      <div class="action">
        <pg-button
          variant="outlined"
          .label=${this._pending===!0?i(e,"settings.save.pending"):i(e,"settings.schedule.cta")}
          .disabled=${this._locked()}
          @click=${this._onSave}
        ></pg-button>
        ${this._dirty()&&this._loadState==="ready"?o`<pg-button
              variant="text"
              .label=${i(e,"settings.discard")}
              .disabled=${this._locked()}
              @click=${this._onDiscard}
            ></pg-button>`:d}
      </div>
      <div class="trailing">${this._renderTrailing(e)}</div>
    </section>`}};customElements.get("pg-settings-schedule-card")||customElements.define("pg-settings-schedule-card",Ur);function $d(){let s=document.activeElement;for(;s?.shadowRoot?.activeElement;)s=s.shadowRoot.activeElement;return s}var $=class extends g{constructor(){super(...arguments);this._opener=null;this._onCancel=e=>{if(!kn(this.pending,"escape")){e.preventDefault();return}this._cancel()};this._onBackdrop=e=>{let t=this._dialogEl;if(t===null||e.target!==t)return;let r=t.getBoundingClientRect();e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom||kn(this.pending,"backdrop")&&this._cancel()}}static{this.properties={lang:{type:String},dialogKind:{type:String},heading:{type:String},pending:{type:Boolean},errorText:{type:String}}}static{this.styles=[m,V,h`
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
    `]}submitDetail(){return null}submitVariant(){return"filled"}cancelVariant(){return"text"}submitDisabled(){return!1}submitVisible(){return!0}cancelLabelKey(){return`${this.dialogKind}.cancel`}get _dialogEl(){return this.renderRoot.querySelector("dialog")}get isOpen(){return this._dialogEl?.open??!1}open(){this._opener=$d();let e=this._dialogEl;e&&!e.open&&e.showModal()}close(){this._finish()}submit(){this.pending||this.dispatchEvent(new CustomEvent("pg-submit",{detail:this.submitDetail(),bubbles:!0,composed:!0}))}_finish(){let e=this._dialogEl;e?.open&&e.close(),this._opener?.isConnected&&this._opener.focus()}_cancel(){this.dispatchEvent(new CustomEvent("pg-cancel",{bubbles:!0,composed:!0})),this._finish()}_cancelLabel(){return i(this.lang,this.cancelLabelKey())}submitLabel(){return i(this.lang,La(this.dialogKind,this.pending))}render(){return o`
      <dialog @cancel=${this._onCancel} @click=${this._onBackdrop}>
        <h2 class="title pg-heading">${this.heading}</h2>
        ${this.renderBody()}
        ${this.errorText?o`<p class="alert pg-body" role="alert">${this.errorText}</p>`:d}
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
              ></pg-button>`:d}
        </div>
      </dialog>
    `}};var Or=class extends ${static{this.styles=[...$.styles]}open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}cancelVariant(){return"outlined"}cancelLabelKey(){return"training.cancel.keep"}submitVariant(){return"filled-danger"}submitLabel(){return i(this.lang,this.pending?"training.cancel.pending":"training.cancel.cta")}_focusInitial(){this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let n=this.lang??"en";return o`<p class="pg-body">${i(n,"training.cancel.body")}</p>`}};customElements.get("pg-training-cancel-dialog")||customElements.define("pg-training-cancel-dialog",Or);var Ir=class extends g{static{this.properties={lang:{type:String},tz:{type:String},runs:{attribute:!1}}}static{this.styles=[m,h`
      :host {
        display: block;
        container-type: inline-size;
      }

      .heading {
        margin: 0 0 8px;
      }

      .table {
        font-variant-numeric: tabular-nums;
      }

      .hrow,
      .rrow {
        display: grid;
        grid-template-columns: 1.7fr 1fr 1fr 1.3fr 1fr 1.1fr 0.9fr;
        gap: 8px;
        align-items: center;
        overflow-wrap: anywhere;
      }

      .hrow {
        padding-block: 8px;
        color: var(--pg-text-2);
      }

      .rrow {
        min-height: 44px;
        border-bottom: 1px solid var(--pg-divider);
      }

      .cell {
        min-width: 0;
      }

      /* The last three columns and their headers are end-aligned (S58). */
      .c-candidates,
      .c-tokens,
      .c-cost {
        text-align: end;
      }

      .c-started {
        grid-column: 1;
      }

      .c-duration {
        grid-column: 2;
      }

      .c-trigger {
        grid-column: 3;
      }

      .c-outcome {
        grid-column: 4;
      }

      .c-candidates {
        grid-column: 5;
      }

      .c-tokens {
        grid-column: 6;
      }

      .c-cost {
        grid-column: 7;
      }

      /* A zero-height wrap marker, present only in the narrow reflow (where the
         row becomes a wrapping flex line): the labelled values wrap after it.
         Hidden at full width, where the row is a plain 7-column grid. */
      .brk {
        display: none;
      }

      /* The narrow inline labels are hidden until the reflow. */
      .mini {
        display: none;
      }

      .note {
        margin: 8px 0 0;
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

      @container (max-width: 559px) {
        .hrow {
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
          display: flex;
          flex-wrap: wrap;
          align-items: baseline;
          gap: 4px 16px;
          min-height: 44px;
          padding-block: 8px;
        }

        /* DOM order is the header order (S58) so assistive technology reads each
           value against the right column header; the CSS order property places
           them visually: row 1 Started + Outcome (Outcome at the end), row 2 the
           five labelled values as one wrapping group after the zero-height .brk
           marker. */
        .c-started {
          order: 1;
          font-weight: 500;
          color: var(--pg-text);
        }

        .c-outcome {
          order: 2;
          text-align: end;
          margin-inline-start: auto;
        }

        .brk {
          display: block;
          order: 3;
          flex-basis: 100%;
          height: 0;
        }

        .c-duration {
          order: 4;
        }

        .c-trigger {
          order: 5;
        }

        .c-candidates {
          order: 6;
          text-align: start;
        }

        .c-tokens {
          order: 7;
        }

        .c-cost {
          order: 8;
        }

        .mini {
          display: inline;
          /* The label and its value are adjacent inline spans with no whitespace
             between them in the template, so they would run together
             ("Duration5 min"); an inline-end gap keeps them apart in the narrow
             reflow (review OpenCode MEDIUM round 2 L211). */
          margin-inline-end: 4px;
          color: var(--pg-text-2);
        }
      }
    `]}_row(n,e){let t=Kt(e,n,this.tz),r=Vt(e,n),a=Ht(e,n),l=N(n,e.candidates)??i(n,"common.na");return o`<div class="rrow pg-body" role="row">
      <span
        class="cell c-started"
        role="cell"
        title=${t.title??d}
        >${t.text}</span
      >
      <span class="cell c-duration" role="cell">
        <span class="mini pg-label" aria-hidden="true"
          >${i(n,"training.col.duration")}</span
        ><span class="val">${Nt(e,n)}</span>
      </span>
      <span class="cell c-trigger" role="cell">
        <span class="mini pg-label" aria-hidden="true"
          >${i(n,"training.col.trigger")}</span
        ><span class="val">${zo(e.trigger,n)}</span>
      </span>
      <span class="cell c-outcome" role="cell">${nt(e.outcome,n)}</span>
      <span class="brk" aria-hidden="true"></span>
      <span class="cell c-candidates" role="cell">
        <span class="mini pg-label" aria-hidden="true"
          >${i(n,"training.col.candidates")}</span
        ><span class="val">${l}</span>
      </span>
      <span class="cell c-tokens" role="cell" title=${r.title??d}>
        <span class="mini pg-label" aria-hidden="true"
          >${i(n,"training.col.tokens")}</span
        ><span class="val">${r.text}</span>
      </span>
      <span class="cell c-cost" role="cell" title=${a.title??d}>
        <span class="mini pg-label" aria-hidden="true"
          >${i(n,"training.col.cost")}</span
        ><span class="val">${a.text}</span>
      </span>
    </div>`}render(){let n=this.lang??"en",e=this.runs??[],t=i(n,"training.history.heading");return o`
      <h3 class="heading pg-heading">${t}</h3>
      <div class="table" role="table" aria-label=${t}>
        <div class="hrow pg-term" role="row">
          <span class="cell c-started" role="columnheader"
            >${i(n,"training.col.started")}</span
          >
          <span class="cell c-duration" role="columnheader"
            >${i(n,"training.col.duration")}</span
          >
          <span class="cell c-trigger" role="columnheader"
            >${i(n,"training.col.trigger")}</span
          >
          <span class="cell c-outcome" role="columnheader"
            >${i(n,"training.col.outcome")}</span
          >
          <span class="cell c-candidates" role="columnheader"
            >${i(n,"training.col.candidates")}</span
          >
          <span class="cell c-tokens" role="columnheader"
            >${i(n,"training.col.tokens")}</span
          >
          <span
            class="cell c-cost"
            role="columnheader"
            aria-label=${i(n,"training.col.cost_aria")}
            >${i(n,"training.col.cost")}</span
          >
        </div>
        ${e.map(r=>this._row(n,r))}
      </div>
      <p class="note pg-label">${i(n,"training.history.note")}</p>
    `}};customElements.get("pg-training-history")||customElements.define("pg-training-history",Ir);var Sd={"settings-budget":"pg-settings-budget-card","settings-llm":"pg-settings-llm-card","settings-consent":"pg-settings-llm-card"},Fr=class extends g{constructor(){super(...arguments);this._loadState="loading";this._pendingFocus=null;this._firstReadDone=!1;this._state=null;this._readSeq=Bo();this._history=null;this._historyError=!1;this._busy=!1;this._startPending=!1;this._refusal=null;this._cancelPending=!1;this._cancelError=null;this._selfCancelled=!1;this._poller=null;this._activeBaselineId=null;this._report=null;this._reportError=!1;this._runValidationPending=!1;this._validationError=null;this._validationStartedHere=!1;this._onVisibilityChange=()=>{this._poller?.visibilityChanged()};this._onSettingsSaved=()=>{this._read({busy:!1}),this._refreshSettingsCards()};this._onRetry=()=>{this.refresh()};this._onStart=async()=>{if(this._startPending||this.hass===void 0)return;let e=this._state;if(!(e!==null&&this._startBlocked(e))){this._refusal=null,this._startPending=!0,this.requestUpdate();try{let t=await ks(this.hass);t.ok?(this._applyAuthoritativeState(t.state),this._poller?.update(t.state),this._focusHeading()):this._showRefusal(Ar(t.refused.code,t.refused.details?.days_remaining??null,this._lang()))}catch(t){this._showRefusal({text:i(this._lang(),"error.generic",{code:w(t)}),actionLabel:null,target:null})}finally{this._startPending=!1,this.requestUpdate()}}};this._onRunValidation=async()=>{if(this._runValidationPending||this.hass===void 0)return;let e=this._state;if(!(e!==null&&this._validationBlocked(e))){this._validationError=null,this._runValidationPending=!0,this.requestUpdate();try{let t=await $s(this.hass);t.ok?(this._validationStartedHere=!0,this._applyAuthoritativeState(t.state),this._poller?.update(t.state)):t.refused.code==="already_running"?this._showRefusal(Ar(t.refused.code,null,this._lang())):this._showValidationError(t.refused.code)}catch(t){this._showValidationError(w(t))}finally{this._runValidationPending=!1,this.requestUpdate()}}};this._onReportRetry=()=>{this._readReport().then(()=>this.requestUpdate())};this._onOpenReport=()=>{this.dispatchEvent(new CustomEvent("pg-training-navigate",{detail:"devices-report",bubbles:!0,composed:!0}))};this._onCancelOpen=()=>{this.hass!==void 0&&(this._cancelError=null,this._cancelDialogEl()?.open())};this._onHistoryRetry=()=>{this._readHistory().then(()=>this.requestUpdate())};this._onCancelSubmit=async()=>{if(!(this._cancelPending||this.hass===void 0)){this._cancelPending=!0,this._cancelError=null,this._selfCancelled=!0,this.requestUpdate();try{let e=await xs(this.hass);if(e.ok){this._cancelAnswer(e);return}this._cancelFailed(e.refused.code)}catch(e){this._cancelFailed(w(e))}}};this._onRefusalAction=()=>{let e=this._refusal;if(!(e===null||e.target===null)){if(e.target.startsWith("settings-")){this._focusSettings(e.target);return}this.dispatchEvent(new CustomEvent("pg-training-navigate",{detail:e.target,bubbles:!0,composed:!0}))}}}static{this.properties={hass:{attribute:!1},lang:{type:String},tz:{type:String},offline:{type:Boolean}}}static{this.styles=[m,h`
      :host {
        display: block;
        container-type: inline-size;
        max-width: 720px;
      }

      .page {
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

      .heading,
      .lead {
        margin: 0;
      }

      .lead {
        margin-top: 8px;
      }

      .body {
        margin: 8px 0 0;
        overflow-wrap: anywhere;
      }

      /* Card 3 (S57): the chip and the Report-from text on one wrapping line. */
      .chip-row {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 8px;
        margin: 16px 0 0;
      }

      .run-at {
        color: var(--pg-text-2);
      }

      .rows {
        margin: 16px 0 0;
        display: flex;
        flex-direction: column;
        gap: 8px;
      }

      .row {
        display: grid;
        grid-template-columns: minmax(120px, 200px) minmax(0, 1fr);
        column-gap: 16px;
      }

      @container (max-width: 539px) {
        .row {
          grid-template-columns: minmax(0, 1fr);
          row-gap: 4px;
        }
      }

      .term,
      .value {
        margin: 0;
        overflow-wrap: anywhere;
      }

      .action {
        margin-top: 16px;
        display: flex;
      }

      @container (max-width: 599px) {
        .action pg-button {
          flex: 1 1 auto;
        }
      }

      .trailing {
        margin-top: 16px;
      }

      .trailing:empty {
        display: none;
      }

      .state {
        padding: 48px 0;
        text-align: center;
      }

      .state-heading {
        margin: 0;
      }

      .state-body {
        max-width: 40em;
        margin: 8px auto 0;
        color: var(--pg-text-2);
      }

      .skeleton {
        display: flex;
        flex-direction: column;
        gap: 32px;
      }

      .skeleton-block {
        border-radius: 4px;
        background: var(--pg-chip);
      }

      .skeleton-card1 {
        height: 232px;
      }

      .skeleton-card2 {
        height: 96px;
      }

      /* The Settings area (S70): 32 px below card 4 comes from the page gap; the
         area's own 16 px gap puts the h2 16 px above the first card. */
      .settings-area {
        display: flex;
        flex-direction: column;
        gap: 16px;
      }

      .settings-heading {
        margin: 0;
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
    `]}_lang(){return this.lang??"en"}connectedCallback(){super.connectedCallback(),document.addEventListener("visibilitychange",this._onVisibilityChange),this._poller=this._createPoller(),this._read({busy:!1})}disconnectedCallback(){super.disconnectedCallback(),document.removeEventListener("visibilitychange",this._onVisibilityChange),this._poller?.stop(),this._poller=null,this._pendingFocus=null}updated(e){e.has("offline")&&e.get("offline")===!0&&this.offline!==!0&&this._poller?.visibilityChanged()}_createPoller(){return Vo({read:()=>this._readState(),setTimeout:(e,t)=>window.setTimeout(e,t),clearTimeout:e=>window.clearTimeout(e),visible:()=>document.visibilityState==="visible",connected:()=>this.hass?.connected===!0,onState:e=>this._applyAuthoritativeState(e),onEnded:e=>{this._onEnded(e)}})}async _readState(){let e=await hn(this.hass);if(!e.ok)throw new Error(e.refused.code);return e.state}_applyState(e){let t=this._state!==null&&te(this._state)==="learning";this._state=e,this._loadState="ready",!t&&te(e)==="learning"&&(this._activeBaselineId=this._history?.[0]?.id??null),this.requestUpdate()}_applyAuthoritativeState(e){this._readSeq.supersede(),this._applyState(e)}async _read(e){if(this.hass===void 0)return;let t=this._readSeq.start();e.busy&&(this._busy=!0,this.requestUpdate());try{let r=await hn(this.hass);if(!this._readSeq.isCurrent(t))return;if(!r.ok){this._readFailed(r.refused.code);return}this._applyState(r.state),this._poller?.update(r.state)}catch(r){if(!this._readSeq.isCurrent(t))return;this._readFailed(w(r));return}finally{e.busy&&this._readSeq.isCurrent(t)&&(this._busy=!1)}await this._readHistory(),await this._readReport(),this.requestUpdate(),this._firstReadDone=!0,this._flushPendingFocus()}focusSettingsTarget(e){if(this._loadState==="ready"&&this._firstReadDone){this._focusSettings(e);return}this._pendingFocus=e}_flushPendingFocus(){let e=this._pendingFocus;this._pendingFocus=null,e!==null&&this._loadState==="ready"&&this._focusSettings(e)}_readFailed(e){if(this._pendingFocus=null,e==="unauthorized"){this._loadState="forbidden",this.requestUpdate();return}this._state===null&&(this._loadState=e==="not_loaded"?"not_loaded":"error",this.requestUpdate())}async _readHistory(){try{let e=await gn(this.hass);return e.ok?(this._history=e.runs,this._historyError=!1,!0):(this._historyError=!0,!1)}catch{return this._historyError=!0,!1}}async _readReport(){if(this.hass!==void 0)try{this._report=await ut(this.hass),this._reportError=!1}catch{this._reportError=!0}}refresh(){this._read({busy:!0}),this._refreshSettingsCards()}_refreshSettingsCards(){this.renderRoot.querySelectorAll("pg-settings-options-card, pg-settings-budget-card, pg-settings-schedule-card, pg-settings-llm-card").forEach(e=>{e.refresh()})}async _onEnded(e){if(e==="validation"){await this._onValidationEnded();return}if(e!=="learning")return;let t=this._activeBaselineId,r=this._selfCancelled;this._selfCancelled=!1;let a=!1,l=null,c=null;try{let u=await gn(this.hass);u.ok?(this._history=u.runs,this._historyError=!1,a=!0,l=u.runs[0]?.id??null,c=u.runs[0]?.outcome??null):this._historyError=!0}catch{this._historyError=!0}this.requestUpdate(),!(!a||r)&&l!==null&&l!==t&&this._toast("training.toast.run_ended",{outcome:nt(c,this._lang())})}async _onValidationEnded(){let e=this._validationStartedHere;this._validationStartedHere=!1;let t=(this._state?.validation?.last_failure??null)!==null;await this._readReport(),this.requestUpdate(),e&&!t&&this._toast("training.toast.validation_done")}_toast(e,t){this.dispatchEvent(new CustomEvent("pg-training-toast",{detail:{key:e,params:t},bubbles:!0,composed:!0}))}_startBlocked(e){return this.offline===!0||e.running_job!==null&&e.running_job!==void 0}_validationBlocked(e){return this.offline===!0||te(e)!==null}_showValidationError(e){this._validationError=e,this.requestUpdate(),this.updateComplete.then(()=>{this.renderRoot.querySelector(".validation-error")?.focus()})}_showRefusal(e){this._refusal=e,this.requestUpdate(),this.updateComplete.then(()=>{this.renderRoot.querySelector(".trailing.refusal")?.focus()})}_focusHeading(){this.updateComplete.then(()=>{this.renderRoot.querySelector("h2.heading")?.focus()})}_cancelDialogEl(){return this.renderRoot.querySelector("pg-training-cancel-dialog")}async _cancelAnswer(e){this._applyAuthoritativeState(e.state),this._poller?.update(e.state),te(e.state)===null&&(this._selfCancelled=!1),await this.updateComplete,this._cancelDialogEl()?.close(),this._cancelPending=!1,this._focusHeading(),this._toast(Ao(e)),await this._readHistory(),this.requestUpdate()}_cancelFailed(e){this._selfCancelled=!1,this._cancelError=i(this._lang(),"training.cancel.error",{code:e}),this._cancelPending=!1,this.requestUpdate()}_renderLoading(e){return o`<div class="skeleton" aria-busy="true">
      <span class="visually-hidden">${i(e,"common.loading")}</span>
      <div class="skeleton-block skeleton-card1" aria-hidden="true"></div>
      <div class="skeleton-block skeleton-card2" aria-hidden="true"></div>
    </div>`}_renderError(e){return o`<section class="state">
      <h2 class="state-heading pg-heading">${i(e,"training.error.heading")}</h2>
      <p class="state-body pg-body">${i(e,"error.load_body")}</p>
      <pg-button
        variant="text"
        .label=${i(e,"error.retry")}
        @click=${this._onRetry}
      ></pg-button>
    </section>`}_renderNotLoaded(e){return o`<section class="state">
      <p class="state-body pg-body">${i(e,"error.not_loaded")}</p>
    </section>`}_renderForbidden(e){return o`<section class="state">
      <h2 class="state-heading pg-heading">${i(e,"forbidden.heading")}</h2>
      <p class="state-body pg-body">${i(e,"training.forbidden.body")}</p>
    </section>`}_renderRows(e,t){return o`<dl class="rows">
      ${t.map((r,a)=>a===0?o`<div class="row row-stage">
              <dt class="term pg-term">${i(e,r.term)}</dt>
              <dd class="value pg-heading" aria-live="polite">${r.value}</dd>
            </div>`:o`<div class="row">
              <dt class="term pg-term">${i(e,r.term)}</dt>
              <dd class="value pg-body">${r.value}</dd>
            </div>`)}
    </dl>`}_renderSummaryRows(e,t){return o`<dl class="rows">
      ${t.map((r,a)=>o`<div class="row">
          <dt class="term pg-term">${i(e,r.term)}</dt>
          <dd class="value ${a===0?"pg-heading":"pg-body"}">
            ${r.value}
          </dd>
        </div>`)}
    </dl>`}_busyReason(e,t){let r=Po(t,this.offline===!0);return r===null?"":i(e,r)}_renderStart(e,t){let r=this._startPending===!0,a=this._startBlocked(t);return o`<pg-button
      class="training-start"
      variant="filled"
      .label=${i(e,r?"training.start.pending":"training.start.cta")}
      .disabled=${r||a}
      .description=${this._busyReason(e,t)}
      @click=${this._onStart}
    ></pg-button>`}_renderAction(e,t,r){return r==="running"||r==="cancelling"?this._renderCancel(e,r):this._renderStart(e,t)}_renderCancel(e,t){let r=t==="cancelling";return o`<pg-button
      class="training-cancel"
      variant="outlined"
      .label=${i(e,r?"training.cancel.pending":"training.cancel.cta")}
      .disabled=${r||this.offline===!0}
      @click=${this._onCancelOpen}
    ></pg-button>`}_renderRefusal(e,t){return o`<div
      class="trailing refusal"
      tabindex="-1"
      @pg-action=${this._onRefusalAction}
    >
      <pg-banner
        variant="danger"
        .text=${t.text}
        .actionLabel=${t.actionLabel===null?"":i(e,t.actionLabel)}
      ></pg-banner>
    </div>`}_focusSettings(e){let t=Sd[e];t!==void 0&&this.updateComplete.then(()=>{let r=this.renderRoot.querySelector(t);if(e==="settings-llm"){r?.focusTarget?.("base_url");return}if(e==="settings-consent"){r?.focusTarget?.("grant");return}r?.focusTarget?.("heading")})}_renderTrailing(e,t){let r=Do(t);return r!==null?o`<div class="trailing">
        <pg-banner variant="info" .text=${i(e,r)}></pg-banner>
      </div>`:this._refusal===null?d:this._renderRefusal(e,this._refusal)}_renderStartCard(e,t){let r=Pr(t);return o`<section class="card">
      <h2 class="heading pg-display" tabindex="-1">${i(e,"training.heading")}</h2>
      <p class="lead pg-body">${i(e,"training.lead")}</p>
      ${this._renderRows(e,To(t,e,this.tz))}
      <div class="action">${this._renderAction(e,t,r)}</div>
      ${this._renderTrailing(e,t)}
    </section>`}_renderPopulated(e,t){return o`<div
      class="page"
      aria-busy=${this._busy===!0?"true":d}
    >
      ${this._renderStartCard(e,t)}
      ${this._renderLastRunCard(e)}
      ${this._renderValidationCard(e,t)}
      ${this._renderHistoryCard(e)}
      ${this._renderSettingsArea(e)}
      ${this._renderCancelDialog(e)}
    </div>`}_renderSettingsArea(e){return o`<section class="settings-area">
      <h2 class="settings-heading pg-display">${i(e,"settings.heading")}</h2>
      <pg-settings-llm-card
        .hass=${this.hass}
        .lang=${e}
        .offline=${this.offline===!0}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-llm-card>
      <pg-settings-budget-card
        .hass=${this.hass}
        .lang=${e}
        .offline=${this.offline===!0}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-budget-card>
      <pg-settings-schedule-card
        .hass=${this.hass}
        .lang=${e}
        .offline=${this.offline===!0}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-schedule-card>
      <pg-settings-options-card
        .hass=${this.hass}
        .lang=${e}
        .offline=${this.offline===!0}
        @pg-settings-saved=${this._onSettingsSaved}
      ></pg-settings-options-card>
    </section>`}_renderLastRunCard(e){let t=this._history;return o`<section class="card">
      <h3 class="heading pg-heading">${i(e,"training.last.heading")}</h3>
      ${this._renderLastRunBody(e,t)}
    </section>`}_renderLastRunBody(e,t){if(t===null||t.length===0)return this._historyError?o`<p class="body pg-body">${i(e,"training.history.error")}</p>
            <pg-button
              variant="text"
              .label=${i(e,"error.retry")}
              @click=${this._onHistoryRetry}
            ></pg-button>`:o`<p class="body pg-body">${i(e,"training.last.empty")}</p>`;let r=t[0],a=[{term:"training.col.outcome",value:nt(r.outcome,e)},{term:"training.col.started",value:Kt(r,e,this.tz).text},{term:"training.col.duration",value:Nt(r,e)},{term:"training.last.candidates",value:N(e,r.candidates)??i(e,"common.na")},{term:"training.col.tokens",value:Vt(r,e).text},{term:"training.col.cost",value:Ht(r,e).text}],l=Mo(r.outcome);return o`${this._renderSummaryRows(e,a)}
      ${l===null?d:o`<p class="body pg-body">${i(e,l)}</p>`}`}_renderHistoryCard(e){let t=this._history;return t===null||t.length===0?d:o`<section class="card">
      <pg-training-history
        .lang=${e}
        .tz=${this.tz}
        .runs=${t}
      ></pg-training-history>
    </section>`}_renderValidationCard(e,t){let r=t.validation;if(r==null)return d;let a=qo(e,this.tz,this._report,r.last_failure??null);return o`<section class="card">
      <h3 class="heading pg-heading">${i(e,"training.validation.heading")}</h3>
      <p class="lead pg-body">${i(e,"training.validation.lead")}</p>
      ${this._reportError?o`<p class="body pg-body">${i(e,"training.validation.read_error")}</p>
            <div class="action">
              <pg-button
                variant="text"
                .label=${i(e,"error.retry")}
                @click=${this._onReportRetry}
              ></pg-button>
            </div>`:o`<div class="chip-row">
              <pg-chip .label=${a.chipText}></pg-chip>
              ${a.reportWhen===null?d:o`<span class="run-at pg-label">${a.reportWhen}</span>`}
            </div>
            <p class="body pg-body">${a.bodyText}</p>`}
      ${!this._reportError&&a.showOpen?o`<div class="action">
            <pg-button
              class="training-validation-open"
              variant="text"
              .label=${i(e,"training.validation.open")}
              @click=${this._onOpenReport}
            ></pg-button>
          </div>`:d}
      <div class="action">${this._renderValidationRun(e,t)}</div>
      ${this._renderValidationError(e)}
    </section>`}_renderValidationRun(e,t){let r=this._runValidationPending===!0,a=this._validationBlocked(t);return o`<pg-button
      class="training-validation-run"
      variant="outlined"
      .label=${i(e,r?"training.validation.pending":"training.validation.run")}
      .disabled=${r||a}
      .description=${this._busyReason(e,t)}
      @click=${this._onRunValidation}
    ></pg-button>`}_renderValidationError(e){return this._validationError===null?d:o`<div class="action validation-error" tabindex="-1">
      <pg-banner
        variant="danger"
        .text=${i(e,"error.generic",{code:this._validationError})}
      ></pg-banner>
    </div>`}_renderCancelDialog(e){return o`<pg-training-cancel-dialog
      .lang=${e}
      .dialogKind=${"trcancel"}
      .heading=${i(e,"training.cancel.title")}
      .pending=${this._cancelPending===!0}
      .errorText=${this._cancelError}
      @pg-submit=${this._onCancelSubmit}
    ></pg-training-cancel-dialog>`}render(){let e=this._lang(),t=this._loadState;return t==="not_loaded"?this._renderNotLoaded(e):t==="forbidden"?this._renderForbidden(e):this._state===null?t==="error"?this._renderError(e):this._renderLoading(e):this._renderPopulated(e,this._state)}};customElements.get("pg-training-tab")||customElements.define("pg-training-tab",Fr);var Wr=class extends ${open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}submitVariant(){return"filled-danger"}cancelLabelKey(){return"capdel.cancel"}_focusInitial(){if(Ba!=="cancel")return;this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let n=this.lang??"en";return o`<p class="pg-body">${i(n,"capdel.body")}</p>`}};customElements.get("pg-capture-delete-dialog")||customElements.define("pg-capture-delete-dialog",Wr);var Gr=class extends ${constructor(){super(...arguments);this._target=null;this._name="";this._serverInvalid=!1;this._onSelect=e=>{let t=e.target.value;if(this._serverInvalid=!1,t==="")this._target=null;else if(t==="new")this._target={kind:"new_device",id:"",name:""};else{let r=t.indexOf(":"),a=t.slice(0,r),l=t.slice(r+1);(a==="candidate"||a==="device")&&(this._target={kind:a,id:l,name:""})}this.requestUpdate()};this._onName=e=>{this._name=e.target.value,this._serverInvalid&&(this._serverInvalid=!1),this.requestUpdate()}}static{this.properties={...$.properties,targets:{attribute:!1},initialTarget:{attribute:!1},initialName:{type:String}}}open(){this._serverInvalid=!1,this._target=this.initialTarget??null,this._name=this.initialName??"",this.requestUpdate(),super.open(),this.updateComplete.then(()=>this._focusSelect())}showNameInvalid(){this._serverInvalid=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusName())}submitDetail(){return{target:this._target,name:this._name}}_value(){let e=this._target;return e===null?"":e.kind==="new_device"?"new":`${e.kind}:${e.id}`}_focusSelect(){this.renderRoot.querySelector("select")?.focus()}_focusName(){let e=this.renderRoot.querySelector("input");e?.focus(),e?.select()}_renderTargets(e){let t=this.targets?.candidates??[],r=this.targets?.devices??[],a=this._value();return o`<select
      id="capre-target"
      .value=${a}
      ?disabled=${this.pending}
      @change=${this._onSelect}
    >
      <option value="" disabled selected=${a===""?"":d}>
        ${i(e,"cap.target.choose")}
      </option>
      <option value="new">${i(e,"cap.target.new")}</option>
      ${t.length>0?o`<optgroup label=${i(e,"group.candidates")}>
            ${t.map(l=>o`<option value=${`candidate:${l.id}`}>
                ${l.name??i(e,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:d}
      ${r.length>0?o`<optgroup label=${i(e,"group.devices")}>
            ${r.map(l=>o`<option value=${`device:${l.id}`}>
                ${l.name??i(e,"candidate.unnamed")}
              </option>`)}
          </optgroup>`:d}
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
              aria-invalid=${this._serverInvalid?"true":d}
              aria-describedby="capre-name-slot"
              @input=${this._onName}
            />
            <span
              id="capre-name-slot"
              class="pg-label ${this._serverInvalid?"field-error":"field-hint"}"
            >
              ${this._serverInvalid?i(e,"name.invalid"):d}
            </span>
          </div>`:d}
    `}};customElements.get("pg-capture-reassign-dialog")||customElements.define("pg-capture-reassign-dialog",Gr);var jr=class extends ${constructor(){super(...arguments);this._value="";this._serverInvalid=!1;this._onInput=e=>{this._value=e.target.value,this._serverInvalid&&(this._serverInvalid=!1),this.requestUpdate()};this._onKeydown=e=>{e.key==="Enter"&&(e.preventDefault(),this.submit())}}static{this.properties={...$.properties,initialName:{attribute:!1},firstLabel:{type:String}}}open(){this._serverInvalid=!1,this._value=this.initialName??"",super.open(),this.updateComplete.then(()=>this._focusField())}showNameInvalid(){this._serverInvalid=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusField())}submitDetail(){return{name:this._value}}_focusField(){let e=this.renderRoot.querySelector("input");e&&(e.focus(),e.select())}renderBody(){let e=this.lang??"en",t=this._serverInvalid,r=!t&&kt(this._value);return o`
      <div class="field-row">
        <label class="pg-label" for="rename-name"
          >${i(e,"rename.field")}</label
        >
        <input
          id="rename-name"
          type="text"
          .value=${this._value}
          ?disabled=${this.pending}
          aria-invalid=${t?"true":d}
          aria-describedby="rename-name-slot"
          @input=${this._onInput}
          @keydown=${this._onKeydown}
        />
        <span
          id="rename-name-slot"
          class="pg-label ${t?"field-error":"field-hint"}"
        >
          ${t||r?i(e,"name.invalid"):d}
        </span>
      </div>
      ${this.firstLabel?o`<p class="pg-label first-seen">
            ${i(e,"rename.first_seen",{label:this.firstLabel})}
          </p>`:d}
    `}};customElements.get("pg-rename-dialog")||customElements.define("pg-rename-dialog",jr);var Zr=class extends ${constructor(){super(...arguments);this._value="";this._override=!1;this._serverInvalid=!1;this._gateShown=!1;this._onInput=e=>{this._value=e.target.value,this._serverInvalid&&(this._serverInvalid=!1),this.requestUpdate()};this._onOverride=e=>{this._override=e.target.checked};this._onKeydown=e=>{e.key==="Enter"&&(e.preventDefault(),this.submit())}}static{this.properties={...$.properties,initialName:{attribute:!1},status:{type:String},gate:{attribute:!1}}}open(){this._serverInvalid=!1,this._override=!1,this._gateShown=!1,this._value=this.initialName??"",super.open(),this.updateComplete.then(()=>this._focusField())}showNameInvalid(){this._serverInvalid=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusField())}showGate(){this._gateShown=!0,this.requestUpdate()}submitDetail(){return{name:this._value,override:this._override}}_focusField(){let e=this.renderRoot.querySelector("input[type='text']");e&&(e.focus(),e.select())}static{this.styles=[...$.styles,h`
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
    `]}renderBody(){let e=this.lang??"en",t=this.status==="preview"||this.status==="capture_preview",r=this.gate??null,a=r!==null||this._gateShown,l=this._serverInvalid,c=!l&&kt(this._value);return o`
      <p class="pg-body">${i(e,"confirm.body")}</p>
      ${r?o`<p class="warning pg-body">
            ${i(e,"confirm.warn_gate",{runs:L(e,"runs_captured",r.n),required:r.required})}
          </p>`:t?o`<p class="warning pg-body">${i(e,"confirm.warn_preview")}</p>`:d}
      <div class="field-row">
        <label class="pg-label" for="confirm-name"
          >${i(e,"confirm.field")}</label
        >
        <input
          id="confirm-name"
          type="text"
          .value=${this._value}
          ?disabled=${this.pending}
          aria-invalid=${l?"true":d}
          aria-describedby="confirm-name-slot"
          @input=${this._onInput}
          @keydown=${this._onKeydown}
        />
        <span
          id="confirm-name-slot"
          class="pg-label ${l?"field-error":"field-hint"}"
        >
          ${l||c?i(e,"name.invalid"):d}
        </span>
      </div>
      ${a?o`<label class="anyway-row">
            <input
              type="checkbox"
              .checked=${this._override}
              ?disabled=${this.pending}
              @change=${this._onOverride}
            />
            <span class="pg-body">${i(e,"confirm.anyway")}</span>
          </label>`:d}
    `}};customElements.get("pg-confirm-dialog")||customElements.define("pg-confirm-dialog",Zr);var Yr=class extends ${constructor(){super(...arguments);this._ticked=new Set;this._onTick=e=>{let t=e.target,r=t.value;t.checked?this._ticked.add(r):this._ticked.delete(r),this.requestUpdate()}}static{this.properties={...$.properties,rows:{attribute:!1},targetId:{type:String},targetKind:{type:String},replaceNote:{type:Boolean}}}open(){this._ticked=new Set,super.open();let e=(this.rows??[]).length===0;this.updateComplete.then(()=>{e?this._focusCancel():this._focusFirst()})}cancelLabelKey(){return this.targetKind==="device"?"mrg.dev.cancel":"merge.cancel"}cancelVariant(){return this.targetKind==="device"?"outlined":"text"}submitLabel(){return this.targetKind==="device"?i(this.lang,this.pending?"mrg.dev.pending":"mrg.dev.cta"):super.submitLabel()}submitVisible(){return this.targetKind==="device"?(this.rows??[]).length>0:super.submitVisible()}submitDetail(){return{sources:this._resolvedSources()}}submitDisabled(){return this._resolvedSources().length===0}_resolvedSources(){return Da(this.rows??[],[...this._ticked],this.targetId)}_focusFirst(){this.renderRoot.querySelector("input[type='checkbox']")?.focus()}_focusCancel(){let e=this.renderRoot.querySelector(".footer pg-button");(e?.shadowRoot?.querySelector("button")??e)?.focus()}_meta(e,t){let r=i(e,"common.na");if(t.share_train===null||t.share_train===void 0)return r;let a=pe(e,t.share_train)??r;return i(e,"row.share",{pct:a})}static{this.styles=[...$.styles,h`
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
    `]}renderBody(){let e=this.lang??"en",t=this.targetKind==="device",r=this.rows??[],a=t&&r.length===0,l=t?"mrg.dev.body":"merge.body",c=t?"mrg.dev.field":"merge.field",u=this._resolvedSources().length===0;return o`
      <p class="pg-body">${i(e,l)}</p>
      ${t&&this.replaceNote?o`<p class="replace pg-label">${i(e,"mrg.dev.replace_note")}</p>`:d}
      ${a?o`<p class="empty pg-body">${i(e,"mrg.dev.none")}</p>`:o`
            <p class="group-label pg-label" id="merge-field">
              ${i(e,c)}
            </p>
            <div class="list" role="group" aria-labelledby="merge-field">
              ${r.map(p=>o`<label class="row">
                  <input
                    type="checkbox"
                    .value=${p.signature_id}
                    ?checked=${this._ticked.has(p.signature_id)}
                    ?disabled=${this.pending}
                    @change=${this._onTick}
                  />
                  <span class="mark" aria-hidden="true"></span>
                  <span class="meta-wrap">
                    <span class="name pg-body"
                      >${p.name??i(e,"candidate.unnamed")}</span
                    >
                    <span class="meta pg-label">${this._meta(e,p)}</span>
                  </span>
                </label>`)}
            </div>
            ${u?o`<p class="helper pg-label">${i(e,"merge.none_selected")}</p>`:d}
          `}
    `}};customElements.get("pg-merge-dialog")||customElements.define("pg-merge-dialog",Yr);var Jr=class s extends ${constructor(){super(...arguments);this._pick=null;this._group=`merge-device-${s._seq+=1}`;this._onPick=e=>{let t=e.target;this._pick=(this.targets??[]).find(r=>r.uuid===t.value)??null,this.requestUpdate()}}static{this.properties={...$.properties,targets:{attribute:!1},preselect:{attribute:!1}}}static{this._seq=0}open(){this._pick=this.preselect!=null?(this.targets??[]).find(t=>t.uuid===this.preselect)??null:null,this.requestUpdate(),super.open();let e=(this.targets??[]).length===0;this.updateComplete.then(()=>{e?this._focusCancel():this._focusFirst()})}cancelLabelKey(){return"mrg.cand.cancel"}cancelVariant(){return"outlined"}submitLabel(){return i(this.lang,this.pending?"mrg.cand.pending":"mrg.cand.cta")}submitVisible(){return(this.targets??[]).length>0}submitDisabled(){return this._pick===null}submitDetail(){return{target:this._pick}}_focusFirst(){let e=this.renderRoot.querySelector("input[type='radio']:checked")??this.renderRoot.querySelector("input[type='radio']");e?.focus(),e?.scrollIntoView({block:"nearest"})}_focusCancel(){let e=this.renderRoot.querySelector(".footer pg-button");(e?.shadowRoot?.querySelector("button")??e)?.focus()}_meta(e,t){let r=i(e,"common.na"),a=t.unvalidated?i(e,"dev.chip.unvalidated"):t.via==="plug_session"?i(e,"dev.chip.validated_session"):t.via==="class_holdout"?i(e,"dev.chip.validated_class"):r;return t.merge_pending?`${a} · ${i(e,"chip.merge_pending")}`:a}static{this.styles=[...$.styles,h`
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
        ${t.map(r=>o`<label class="row">
            <input
              type="radio"
              class="pick"
              name=${this._group}
              aria-label=${r.name??i(e,"candidate.unnamed")}
              .value=${r.uuid}
              ?checked=${this._pick?.uuid===r.uuid}
              ?disabled=${this.pending}
              @change=${this._onPick}
            />
            <span class="mark" aria-hidden="true"></span>
            <span class="meta-wrap">
              <span class="name pg-body"
                >${r.name??i(e,"candidate.unnamed")}</span
              >
              <span class="meta pg-label">${this._meta(e,r)}</span>
            </span>
          </label>`)}
      </div>
      ${this._pick?.merge_pending?o`<p class="replace pg-label">${i(e,"mrg.dev.replace_note")}</p>`:d}
      ${this._pick===null?o`<p class="helper pg-label">${i(e,"mrg.cand.none_selected")}</p>`:d}
    `}};customElements.get("pg-merge-device-dialog")||customElements.define("pg-merge-device-dialog",Jr);var Xr=class extends ${static{this.styles=[...$.styles,h`
      .title {
        unicode-bidi: isolate;
      }
    `]}open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}cancelVariant(){return"outlined"}cancelLabelKey(){return"mrg.undo.cancel"}submitLabel(){return i(this.lang,this.pending?"mrg.undo.pending":"mrg.undo.cta")}_focusInitial(){this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let n=this.lang??"en";return o`<p class="pg-body">${i(n,"mrg.undo.dialog_body")}</p>`}};customElements.get("pg-merge-undo-dialog")||customElements.define("pg-merge-undo-dialog",Xr);var Qr=class extends ${static{this.properties={...$.properties,targetV:{attribute:!1},undoesMerge:{attribute:!1}}}static{this.styles=[...$.styles,h`
      .title {
        unicode-bidi: isolate;
      }

      .merge-note {
        margin: 8px 0 0;
        color: var(--pg-text);
      }
    `]}open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}cancelVariant(){return"outlined"}cancelLabelKey(){return"dev.rollback.keep"}submitLabel(){return i(this.lang,this.pending?"dev.rollback.pending":"dev.rollback.cta")}_focusInitial(){this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let n=this.lang??"en",e=this.targetV??0;return o`
      <p class="pg-body">${i(n,"dev.rollback.body",{v:e})}</p>
      ${this.undoesMerge?o`<p class="merge-note pg-body">${i(n,"dev.rollback.merge_note")}</p>`:d}
    `}};customElements.get("pg-rollback-dialog")||customElements.define("pg-rollback-dialog",Qr);var ei=class extends ${constructor(){super(...arguments);this._ack=!1;this._expanded=!1;this._onCancelJob=()=>{this.dispatchEvent(new CustomEvent("pg-backfill-cancel",{bubbles:!0,composed:!0}))};this._onToggleDays=()=>{this._expanded=!this._expanded};this._onAck=e=>{this._ack=e.target.checked,this.requestUpdate()}}static{this.properties={...$.properties,tz:{type:String},state:{attribute:!1},device:{attribute:!1},_ack:{state:!0},_expanded:{state:!0}}}open(){this._ack=!1,this._expanded=!1,super.open()}cancelVariant(){return"outlined"}cancelLabelKey(){return"bkf.dlg.close"}submitLabel(){return i(this.lang,this.pending?"bkf.dlg.writing":"bkf.dlg.write")}submitVisible(){return this.state?.job?.state==="running"?!1:(this.state?.preview??null)!==null}submitDisabled(){let e=this.state?.preview??null;return e===null?!0:ua(e,this._ack)!==null}submitDetail(){return{acknowledge:this._ack}}static{this.styles=[...$.styles,h`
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

      .grid + .grid {
        margin-top: 8px;
      }

      dt {
        color: var(--pg-text-2);
      }

      dd {
        margin: 0;
        overflow-wrap: anywhere;
        font-variant-numeric: tabular-nums;
        color: var(--pg-text);
      }

      .progress {
        margin-top: 16px;
      }

      .actions {
        margin-top: 16px;
      }

      .coverage,
      .dismissals,
      .replace,
      .parent {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      pg-notice {
        margin-top: 8px;
      }

      .ack {
        position: relative;
        display: flex;
        align-items: center;
        gap: 8px;
        min-height: 44px;
        margin-top: 8px;
        cursor: pointer;
      }

      /* A native checkbox keeps its semantics and keyboard behaviour; its hit
         target is 44 px (UI-SPEC item 46, the pg-merge-dialog pattern), while the
         .mark span draws the small box the row shows. The label wraps both, so
         the whole row stays clickable. */
      .ack input {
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

      .ack input:checked ~ .mark {
        border-color: var(--pg-accent);
        background: var(--pg-accent);
        box-shadow: inset 0 0 0 3px var(--pg-surface);
      }

      .ack input:focus-visible ~ .mark {
        outline: 2px solid var(--pg-accent);
        outline-offset: 2px;
      }

      .empty {
        margin: 8px 0 0;
        color: var(--pg-text-2);
      }

      .toggle {
        margin-top: 16px;
      }

      .days {
        width: 100%;
        table-layout: fixed;
        border-collapse: collapse;
        margin-top: 8px;
      }

      .days th,
      .days td {
        padding: 8px 0;
        border-bottom: 1px solid var(--pg-divider);
        text-align: start;
        overflow-wrap: anywhere;
      }

      .days .num {
        text-align: end;
        font-variant-numeric: tabular-nums;
      }
    `]}_row(e,t,r){return o`<div>
      <dt class="pg-term">${i(e,t)}</dt>
      <dd class="pg-body">${r}</dd>
    </div>`}_validationChip(e){return this.device===null?d:o`<pg-chip
      .label=${i(e,$e(this.device))}
    ></pg-chip>`}_daysTable(e,t){let r=i(e,"common.na");return o`<table class="days">
      <thead>
        <tr>
          <th class="pg-term" scope="col">${i(e,"bkf.dlg.col_date")}</th>
          <th class="pg-term num" scope="col">${i(e,"bkf.dlg.col_kwh")}</th>
          <th class="pg-term num" scope="col">
            ${i(e,"bkf.dlg.col_coverage")}
          </th>
          <th class="pg-term" scope="col">${i(e,"bkf.dlg.col_gaps")}</th>
        </tr>
      </thead>
      <tbody>
        ${t.map(a=>{let l=a.kwh===null?i(e,"bkf.dlg.no_data"):E(e,a.kwh,2)??i(e,"bkf.dlg.no_data"),c=`${E(e,a.coverage_pct,0)??r} %`,u=a.gap?i(e,"bkf.dlg.gap_hours",{n:a.skipped_hours}):i(e,"bkf.dlg.no_gaps");return o`<tr>
            <td class="pg-body">${pa(a.date,e)}</td>
            <td class="pg-body num">${l}</td>
            <td class="pg-body num">${c}</td>
            <td class="pg-body">${u}</td>
          </tr>`})}
      </tbody>
    </table>`}_previewBody(e,t){let r=i(e,"common.na"),a=this.state?.record??null,l=E(e,t.total_kwh,2)??r;return o`
      <dl class="grid">
        ${this._row(e,"bkf.dlg.total",i(e,"bkf.kwh",{kwh:l}))}
        ${this._row(e,"bkf.dlg.days",String(t.days_covered))}
        ${this._row(e,"bkf.dlg.skipped",String(t.skipped_hours))}
        ${this._row(e,"bkf.dlg.range",O(t.range_start_ms,t.range_end_ms,this.tz,e)??r)}
      </dl>
      <p class="coverage pg-body">
        ${i(e,"bkf.dlg.coverage",{pct:E(e,t.coverage_min_pct,0)??r})}
      </p>
      <dl class="grid">
        <div>
          <dt class="pg-term">${i(e,"bkf.dlg.validation")}</dt>
          <dd class="pg-body">${this._validationChip(e)}</dd>
        </div>
      </dl>
      ${t.unvalidated?o`<pg-notice .label=${i(e,"bkf.dlg.estimate")}></pg-notice>`:d}
      ${t.plug_warning?o`
            <pg-notice
              .label=${i(e,"bkf.dlg.plug",{plugs:t.plug_warning.plugs.join(", ")})}
            ></pg-notice>
            ${t.plug_warning.parent?o`<p class="parent pg-label">
                  ${i(e,"bkf.dlg.plug_parent")}
                </p>`:d}
          `:d}
      <p class="dismissals pg-label">${i(e,"bkf.dlg.dismissals")}</p>
      <p class="replace pg-label">${i(e,"bkf.dlg.replace")}</p>
      ${t.replaces_existing?o`<p class="replace pg-label">
            ${i(e,"bkf.dlg.replace_existing",{when:x(a?.written_at_ms,this.tz,e)??r})}
          </p>`:d}
      ${t.unvalidated?o`<label class="ack">
            <input
              type="checkbox"
              .checked=${this._ack}
              ?disabled=${this.pending}
              @change=${this._onAck}
            />
            <span class="mark" aria-hidden="true"></span>
            <span class="pg-body">${i(e,"bkf.dlg.ack")}</span>
          </label>`:d}
      ${t.row_count===0?o`<p class="empty pg-body">${i(e,"bkf.dlg.empty")}</p>`:d}
      <pg-button
        class="toggle"
        variant="text"
        .ariaExpandedState=${this._expanded?"true":"false"}
        .label=${this._expanded?i(e,"bkf.dlg.days_hide"):i(e,"bkf.dlg.days_show",{n:t.days.length})}
        @click=${this._onToggleDays}
      ></pg-button>
      ${this._expanded?this._daysTable(e,t.days):d}
    `}renderBody(){let e=this.lang??"en",t=this.state?.job??null;if(t!==null&&t.state==="running")return o`
        <p class="pg-body">${i(e,"bkf.dlg.running_body")}</p>
        <pg-progress
          class="progress"
          .lang=${e}
          .job=${t}
        ></pg-progress>
        <div class="actions">
          <pg-button
            variant="outlined"
            .label=${i(e,this.pending?"bkf.job.cancelling":"bkf.job.cancel")}
            .disabled=${this.pending}
            @click=${this._onCancelJob}
          ></pg-button>
        </div>
      `;let r=this.state?.preview??null;if(r===null){let a=t?.state==="cancelled"?"bkf.card.cancelled":"bkf.card.failed";return o`<p class="pg-body">${i(e,a)}</p>`}return this._previewBody(e,r)}};customElements.get("pg-backfill-dialog")||customElements.define("pg-backfill-dialog",ei);var ti=class extends ${static{this.properties={...$.properties,tz:{type:String},record:{attribute:!1}}}static{this.styles=[...$.styles,h`
      .title {
        unicode-bidi: isolate;
      }
    `]}open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}cancelVariant(){return"outlined"}cancelLabelKey(){return"bkf.rm.cancel"}submitVariant(){return"filled-danger"}submitLabel(){return i(this.lang,this.pending?"bkf.rm.pending":"bkf.rm.cta")}_focusInitial(){this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let n=this.lang??"en",e=i(n,"common.na"),t=this.record,r=t?E(n,t.total_kwh,2)??e:e,a=t?x(t.range_start_ms,this.tz,n)??e:e,l=t?x(t.range_end_ms,this.tz,n)??e:e;return o`<p class="pg-body">
      ${i(n,"bkf.rm.body",{kwh:r,from:a,to:l})}
    </p>`}};customElements.get("pg-backfill-remove-dialog")||customElements.define("pg-backfill-remove-dialog",ti);var ni=class extends ${open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}submitVariant(){return"filled-danger"}cancelLabelKey(){return"dismiss.cancel"}_focusInitial(){if(za!=="cancel")return;this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let n=this.lang??"en";return o`<p class="pg-body">${i(n,"dismiss.body")}</p>`}};customElements.get("pg-dismiss-dialog")||customElements.define("pg-dismiss-dialog",ni);var ri=class s extends ${constructor(){super(...arguments);this._choice=null;this._group=`compare-pick-${s._seq+=1}`;this._onPick=e=>{let t=e.target,[r,a]=t.value.split("|");this._choice={kind:r,id:a},this.requestUpdate()}}static{this.properties={...$.properties,candidates:{attribute:!1},devices:{attribute:!1},opener:{attribute:!1},preselect:{attribute:!1}}}static{this._seq=0}open(){let e=this.preselect??null;this._choice=e!==null&&this._rows().some(t=>t.kind===e.kind&&t.id===e.id)?e:null,this.requestUpdate(),super.open(),this.updateComplete.then(()=>this._focusFirst())}submitDetail(){return{choice:this._choice}}submitLabel(){return i(this.lang,"compare.cta")}cancelLabelKey(){return"compare.cancel"}submitDisabled(){return!Aa(this._choice)}submitVisible(){return this._rows().length>0}_rows(){return Pa(this.candidates??[],this.devices??[],this.opener??{kind:"candidate",id:""})}_focusFirst(){let e=this.renderRoot.querySelector("input[type='radio']:checked")??this.renderRoot.querySelector("input[type='radio']");e?.focus(),e?.scrollIntoView({block:"nearest"})}_isChosen(e){return this._choice?.kind===e.kind&&this._choice.id===e.id}_meta(e,t){let r=i(e,t.kind==="device"?"compare.kind_device":"compare.kind_candidate"),a=i(e,t.type==="program"?"kind.program":"kind.switched");return`${r} · ${a}`}_group_block(e,t,r){return r.length===0?d:o`
      <p class="group-label pg-label">${i(e,t)}</p>
      ${r.map(a=>o`<label class="row">
          <input
            type="radio"
            class="pick"
            name=${this._group}
            aria-label=${a.name??i(e,"candidate.unnamed")}
            .value=${`${a.kind}|${a.id}`}
            ?checked=${this._isChosen(a)}
            ?disabled=${this.pending}
            @change=${this._onPick}
          />
          <span class="mark" aria-hidden="true"></span>
          <span class="meta-wrap">
            <span class="name pg-body"
              >${a.name??i(e,"candidate.unnamed")}</span
            >
            <span class="meta pg-label">${this._meta(e,a)}</span>
          </span>
        </label>`)}
    `}static{this.styles=[...$.styles,h`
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
        ${this._group_block(e,"group.candidates",t.filter(r=>r.kind==="candidate"))}
        ${this._group_block(e,"group.devices",t.filter(r=>r.kind==="device"))}
      </div>
    `}};customElements.get("pg-compare-dialog")||customElements.define("pg-compare-dialog",ri);var ii=5e3,ai=1e4,si=class extends g{constructor(){super(...arguments);this._text=null;this._action=null;this._timer=null;this._remaining=ii;this._startedAt=0;this._hovered=!1;this._focused=!1;this._generation=0;this._onMouseEnter=()=>{this._hovered=!0,this._pause()};this._onMouseLeave=()=>{this._hovered=!1,this._resume()};this._onFocusIn=()=>{this._focused=!0,this._pause()};this._onFocusOut=()=>{this._focused=!1,this._resume()};this._onAction=()=>{let e=this._action;this._dismiss(),e?.onAction()}}static{this.styles=[m,h`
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
    `]}show(e,t,r){this._text=e,this._action=t??null,this._remaining=r??(t?ai:ii),this.requestUpdate();let a=++this._generation;this.updateComplete.then(()=>{if(a!==this._generation)return;let l=this.shadowRoot?.activeElement??null;this._focused=l!==null,!this._hovered&&!this._focused&&this._start()})}_start(){this._timer!==null&&clearTimeout(this._timer),this._startedAt=Date.now(),this._timer=setTimeout(()=>this._dismiss(),this._remaining)}_pause(){this._timer!==null&&(clearTimeout(this._timer),this._timer=null,this._remaining=Math.max(0,this._remaining-(Date.now()-this._startedAt)))}_resume(){this._text!==null&&this._timer===null&&!this._hovered&&!this._focused&&this._start()}_dismiss(){this._generation+=1,this._timer!==null&&(clearTimeout(this._timer),this._timer=null),this._remaining=ii,this._text=null,this._action=null,this.requestUpdate()}disconnectedCallback(){super.disconnectedCallback(),this._timer!==null&&(clearTimeout(this._timer),this._timer=null)}_content(){return this._text===null?d:this._action!==null?o`<div class="toast action">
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
    `}};customElements.get("pg-toast")||customElements.define("pg-toast",si);var oi=class extends ${open(){super.open(),this.updateComplete.then(()=>this._focusInitial())}submitVariant(){return"filled-danger"}cancelLabelKey(){return"occcfm.cancel"}submitLabel(){return i(this.lang,this.pending?"occ.dismiss_pending":"occcfm.cta")}submitDetail(){return{confirm_plug_run:!0}}_focusInitial(){this.renderRoot.querySelector(".footer pg-button")?.shadowRoot?.querySelector("button")?.focus()}renderBody(){let n=this.lang??"en";return o`<p class="pg-body">${i(n,"occcfm.body")}</p>`}};customElements.get("pg-occurrence-dismiss-dialog")||customElements.define("pg-occurrence-dismiss-dialog",oi);var Ed=[["training/llm",{tab:"training",focus:"settings-llm"}],["training/budget",{tab:"training",focus:"settings-budget"}]],Yo=new Map(Ed.map(([s,n])=>[`/${s}`,n])),gw=[...Yo.keys()];function Rd(s){if(typeof s!="object"||s===null)return null;let n=s.path;if(typeof n!="string")return null;let e=n.length;for(;e>0&&n.charCodeAt(e-1)===47;)e-=1;return n.slice(0,e)}function Jo(s,n){let e=Rd(n);if(e===null)return{apply:!1,handled:s,target:null};let t=Yo.get(e)??null;return e===s?{apply:!1,handled:s,target:t}:{apply:!0,handled:e,target:t}}var Td=Ci(import.meta.url),Xo=840,Dd={pg:"detail"},li=class extends g{constructor(){super(...arguments);this._info=null;this._rows=null;this._total=0;this._truncated=!1;this._orphanCount=0;this._loading=!1;this._error=null;this._selected=null;this._wide=!1;this._requested=!1;this._wasConnected=!1;this._observer=null;this._lang="en";this._detail=null;this._detailLoading=!1;this._detailError=null;this._detailRequestedFor=null;this._dialog=null;this._dialogPending=!1;this._dialogError=null;this._dialogTarget=null;this._actionError=null;this._actionPreviousIds=[];this._actionRemovedId="";this._mergeTargets=[];this._mergeHiddenN=0;this._reviewMergeOpen=!1;this._reviewMergePending=!1;this._reviewMergeError=null;this._reviewMergeConflict=!1;this._reviewMergeTarget=null;this._reviewMergePreselect=null;this._pushedHistory=!1;this._listRequestSeq=0;this._infoRequestSeq=0;this._detailRequestSeq=0;this._tab="review";this._routeHandled=null;this._devSelected=null;this._devRequestSeq=0;this._devDetail=null;this._devDetailLoading=!1;this._devDetailError=null;this._devDetailRequestedFor=null;this._devDetailRequestSeq=0;this._devConflict=!1;this._devProposalPending=null;this._devProposalError=null;this._devProposalConflict=!1;this._devMergeOpen=!1;this._devMergePending=!1;this._devMergeError=null;this._devMergeConflict=!1;this._devMergeUuid=null;this._devMergeExpectV=null;this._devMergeCandidates=[];this._undoPending=!1;this._undoError=null;this._undoStale=!1;this._undoBlocked=!1;this._undoUuid=null;this._undoExpectV=null;this._rbkOpen=!1;this._rbkTargetV=null;this._rbkUndoesMerge=!1;this._rbkPending=!1;this._rbkError=null;this._rbkStale=!1;this._rbkUuid=null;this._rbkExpectV=null;this._devRenamePending=!1;this._devRenameError=null;this._devRenameConflict=!1;this._devRenameUuid=null;this._devRenameExpect=null;this._bkfState=null;this._bkfRequestSeq=0;this._bkfPoll=null;this._bkfPending=null;this._bkfDialogError=null;this._bkfRefusal=null;this._bkfStale=!1;this._bkfRemoveStale=!1;this._bkfExpect=null;this._bkfAck=!1;this._bkfWrittenAt=null;this._bkfUuid=null;this._occPendingStart=null;this._occConflict=!1;this._occPendingRestore=null;this._occDialogDetail=null;this._occDialogTarget=null;this._occDialogPending=!1;this._occDialogError=null;this._report=null;this._reportLoading=!1;this._reportError=null;this._reportRequestSeq=0;this._compareOpener=null;this._comparePreselect=null;this._compareA=null;this._compareB=null;this._compareData=null;this._compareLoading=!1;this._compareError=null;this._compareRequestSeq=0;this._capture=null;this._captureLoading=!1;this._captureError=null;this._capturePending=null;this._captureActionError=null;this._captureTargetGone=!1;this._captureRequestSeq=0;this._capturePoll=null;this._captureVisible=!0;this._captureTrace=null;this._captureTraceLoading=!1;this._captureTraceFor=null;this._captureTraceSeq=0;this._captureDialog=null;this._captureDialogPending=!1;this._captureDialogError=null;this._residualLoading=!1;this._residualError=null;this._residualSeq=0;this._previewSeq=0;this._captureConflict=!1;this._previewErrCode=null;this._shareState=null;this._shareLoad="loading";this._shareBusy=!1;this._shareConsentPending=!1;this._shareCategoryPending=!1;this._shareDownloadPending=!1;this._shareStatus=null;this._shareAttempt=null;this._shareRefusal=null;this._shareConflict=!1;this._uploadConsentPending=!1;this._uploadRevokePending=!1;this._uploadNowPending=!1;this._uploadSchedulePending=!1;this._uploadAttempt=null;this._uploadBanner=null;this._sharePoll=null;this._shareRequestSeq=0;this._shareBusySeq=0;this._shareOwnsActionError=!1;this._onPopState=e=>{if(e.state?.pg!=="detail"&&!this._pushedHistory)return;this._pushedHistory=!1,this._compareA!==null&&this._closeCompare();let t=!1;this._devSelected!==null&&(this._clearDeviceDetail(),this._devSelected=null,t=!0),this._selected!==null&&(this._clearDetail(),this._selected=null,t=!0),t&&this.requestUpdate()};this._openCompare=(e,t=null)=>{this._compareOpener=e,this._comparePreselect=t,this.requestUpdate(),this.updateComplete.then(()=>this._compareDialogEl()?.open())};this._onCompareAction=()=>{if(this._comparePreselect=null,this._tab==="devices"){let t=this._devDetail?.device;if(!t)return;this._openCompare({kind:"device",id:t.uuid,name:t.name,type:t.kind==="program"?"program":"switched"});return}let e=this._detail?.candidate;e&&this._openCompare({kind:"candidate",id:e.signature_id,name:e.name,type:e.kind==="program"?"program":"switched"})};this._onCompareCancel=()=>{this._compareOpener=null,this._comparePreselect=null,this.requestUpdate()};this._onCompareSubmit=e=>{let t=e.detail?.choice,r=this._compareOpener,a=this._compareDialogEl();this._compareOpener=null,this._comparePreselect=null;let l=t?this._pickFor(t):null;if(r===null||l===null){this.requestUpdate(),this.updateComplete.then(()=>a?.close());return}this._compareA=r,this._compareB=l,this._compareData=null,this._compareError=null,this._compareLoading=!0,this.requestUpdate(),this.updateComplete.then(async()=>{a?.close(),await this._loadCompare()})};this._onCompareReread=()=>{this._loadCompare()};this._onCompareChange=()=>{this._comparePreselect=null,this._compareA!==null&&this._openCompare(this._compareA)};this._onCloseCompare=()=>{this._closeCompare(),this.requestUpdate()};this._onResidualRange=e=>{let t=Number(e.detail);!Number.isFinite(t)||t===v.residual.rangeS||(v.residual={rangeS:t,endMs:null,answer:v.residual.answer},this._loadResidual())};this._onResidualPage=e=>{let t=Number(e.detail);Number.isFinite(t)&&(v.residual={...v.residual,endMs:t>=Date.now()?null:t},this._loadResidual())};this._onResidualZoom=e=>{let t=Number(e.detail);Number.isFinite(t)&&(v.residual={rangeS:21600,endMs:t>=Date.now()?null:t,answer:v.residual.answer},this._loadResidual())};this._onResidualRetry=()=>{this._loadResidual()};this._onDraft=e=>{v.draft=e.detail,this.requestUpdate()};this._onDraftPan=e=>{let t=Number(e.detail);Number.isFinite(t)&&(v.residual={...v.residual,endMs:t>=Date.now()?null:t},this._loadResidual())};this._onPreview=()=>{this._runPreview()};this._onCreate=()=>{this._runCreate()};this._onOpenReview=()=>{this._tab="review",this._loadList(),this.requestUpdate()};this._onVisibility=()=>{this._captureVisible=document.visibilityState!=="hidden",this._captureVisible&&this._tab==="capture"&&this._captureStateValue()==="resolving"&&this._loadCapture()};this._onCaptureTarget=e=>{let t=e.detail;"target"in t&&(v.capture.target=t.target??null,this._captureTargetGone=!1,this._captureActionError=null),"name"in t&&(v.capture.newName=t.name??""),this.requestUpdate()};this._onCaptureStart=()=>{this._captureAction("start")};this._onCaptureStop=()=>{this._captureAction("stop")};this._onCaptureCancel=()=>{this._captureAction("cancel")};this._onCaptureCheck=()=>{this._captureLoading||this._loadCapture()};this._onCaptureDelete=()=>{this._openCaptureDialog("capdel")};this._onCaptureReassign=()=>{this._openCaptureDialog("capre")};this._onCaptureDialogCancel=()=>{this._captureDialog=null,this._captureDialogError=null,this.requestUpdate()};this._onRetryDeviceDetail=()=>{this._devDetailLoading||(this._devDetailError=null,this._devDetailRequestedFor=null,this._ensureDeviceDetail())};this._onReload=()=>{let e=new URL(location.href);e.searchParams.set("ha_cache_bust",String(Date.now())),location.replace(e.toString())};this._onRefresh=()=>{if(this._loadInfo(),this._comparing){this._loadCompare();return}if(this._tab==="devices"){this._devDetailRequestedFor=null,this._loadDevices(),this._loadReport(),this._devicesTabEl()?.refresh();return}if(this._tab==="capture"){this._captureActionError=null,this._loadCapture(),this._loadResidual();return}if(this._tab==="share"){this._actionError=null,this._shareOwnsActionError=!1,this._loadShareState();return}if(this._tab==="training"){this._trainingEl()?.refresh();return}this._loadList(!0),this._detailEl()?.refreshTraces()};this._onTab=e=>{let t=e.detail;if(t!=="review"&&t!=="capture"&&t!=="devices"&&t!=="share"&&t!=="training"||t===this._tab)return;let r=this._tab==="share";this._pushedHistory&&this._leaveNarrowDetail(),this._comparing&&this._closeCompare(),this._tab=t,this._devProposalConflict=!1,this._occConflict=!1,t!=="devices"&&(this._stopBackfillPoll(),this._bkfRefusal=null,this._bkfStale=!1,this._bkfRemoveStale=!1),r&&this._leaveShareTab(),t==="share"?(this._actionError=null,this._shareOwnsActionError=!1,this._loadShareState()):t==="devices"?this._ensureDeviceDetail():t==="capture"?(this._loadCapture(),this._loadResidual()):t==="training"&&(this._actionError=null),this.requestUpdate()};this._onDeviceSelect=e=>{let t=e.detail;typeof t!="string"||!t||t===this._devSelected||(this._comparing&&this._closeCompare(),this._devConflict=!1,this._devProposalConflict=!1,this._devProposalPending=null,this._devProposalError=null,this._clearDeviceDetail(),this._devSelected=t,this._wide||this._pushDetailHistory(),this._ensureDeviceDetail(),this.requestUpdate())};this._onProposalAccept=()=>{this._submitProposal("accept")};this._onProposalDiscard=()=>{this._submitProposal("discard")};this._onProposalReload=()=>{this._devProposalConflict=!1,this._devProposalError=null,this._devDetailRequestedFor=null,this._loadDevices().then(()=>{this.updateComplete.then(()=>{this._devSelected!==null?this._focusDeviceName():this._focusDeviceList()})})};this._onMergeDeviceOpen=()=>{let e=this._devDetail;e!==null&&(this._devMergeUuid=e.device.uuid,this._devMergeExpectV=e.active_v,this._devMergeCandidates=e.merge_candidates??[],this._devMergeOpen=!0,this._devMergePending=!1,this._devMergeError=null,this._devMergeConflict=!1,this.requestUpdate(),this.updateComplete.then(()=>this._devMergeDialogEl()?.open()))};this._onDevMergeCancel=()=>{this._devMergeOpen=!1,this._devMergeError=null,this.requestUpdate()};this._onDevMergeSubmit=async e=>{let t=e.detail;if(this._devMergePending)return;let r=this._devMergeUuid,a=this._devMergeExpectV,l=this._devMergeDialogEl();if(r===null||a===null){this._devMergeOpen=!1,this._devMergeConflict=!0,this.requestUpdate(),this.updateComplete.then(()=>l?.close());return}let c=t.sources??[];this._devMergePending=!0,this._devMergeError=null,this._devMergeConflict=!1,this.requestUpdate();try{if(await cn(this.hass,r,a,c),this._devSelected!==r)return;this._devMergePending=!1,this._devMergeOpen=!1,this._showMergeStartedToast(c),this.requestUpdate(),this.updateComplete.then(()=>{l?.close(),this._focusMergeDeviceButton()}),this._devDetailRequestedFor=null,await this._loadDevices()}catch(u){if(this._devSelected!==r)return;this._devMergePending=!1;let p=w(u);p==="conflict"?(this._devMergeOpen=!1,this._devMergeConflict=!0,this._devMergeError=null,this.requestUpdate(),this.updateComplete.then(()=>{l?.close(),this._focusDevMergeBanner()})):(this._devMergeError=i(this._lang,"error.generic",{code:p}),this.requestUpdate())}};this._onDeviceMergeReload=()=>{this._devMergeConflict=!1,this._devMergeError=null,this._devDetailRequestedFor=null,this._loadDevices().then(()=>{this.updateComplete.then(()=>{this._devSelected!==null?this._focusDeviceName():this._focusDeviceList()})})};this._onMergeUndoOpen=()=>{let e=this._devDetail,t=e?.merge_undo??null;e===null||t===null||t.state!=="available"||typeof t.expect_v!="number"||this.hass.connected!==!0||(this._undoUuid=e.device.uuid,this._undoExpectV=t.expect_v,this._undoPending=!1,this._undoError=null,this._undoStale=!1,this._undoBlocked=!1,this.requestUpdate(),this.updateComplete.then(()=>this._mergeUndoDialogEl()?.open()))};this._onMergeUndoCancel=()=>{this._undoPending=!1,this._undoError=null,this.requestUpdate()};this._onMergeUndoSubmit=async()=>{if(this._undoPending)return;let e=this._undoUuid,t=this._undoExpectV,r=this._mergeUndoDialogEl();if(e===null||t===null){this._undoStale=!0,this._undoError=null,this.requestUpdate(),this.updateComplete.then(()=>r?.close());return}this._undoPending=!0,this._undoError=null,this._undoStale=!1,this._undoBlocked=!1,this.requestUpdate();try{if(await Fi(this.hass,e,t),this._devSelected!==e)return;this._undoPending=!1;let a=this._devDetail?.device.name??i(this._lang,"candidate.unnamed");this._showToastText(i(this._lang,"toast.mrg_undone",{name:a})),this._devDetailRequestedFor=null,this.updateComplete.then(()=>r?.close()),await this._loadDevices(),this.updateComplete.then(()=>this._focusDeviceName())}catch(a){if(this._devSelected!==e)return;this._undoPending=!1;let l=w(a);l==="conflict"?(this._undoStale=!0,this._undoError=null,this.requestUpdate(),this.updateComplete.then(()=>{r?.close(),this._focusMergeUndoBanner()})):l==="merge_undo_blocked"?(this._undoBlocked=!0,this._undoError=null,this.requestUpdate(),this.updateComplete.then(()=>{r?.close(),this._focusMergeUndoBanner()})):(this._undoError=i(this._lang,"error.generic",{code:l}),this.requestUpdate())}};this._onMergeUndoReload=()=>{this._undoStale=!1,this._undoBlocked=!1,this._undoError=null,this._devDetailRequestedFor=null,this._loadDevices().then(()=>{this.updateComplete.then(()=>{this._devSelected!==null?this._focusDeviceName():this._focusDeviceList()})})};this._onRollbackOpen=e=>{let t=this._devDetail;if(t===null||typeof t.active_v!="number"||this.hass.connected!==!0)return;let{v:r,undoes_merge:a}=e.detail;this._rbkUuid=t.device.uuid,this._rbkExpectV=t.active_v,this._rbkTargetV=typeof r=="number"?r:null,this._rbkUndoesMerge=a===!0,this._rbkPending=!1,this._rbkError=null,this._rbkStale=!1,this.requestUpdate(),this.updateComplete.then(()=>this._rollbackDialogEl()?.open())};this._onRollbackCancel=()=>{this._rbkPending=!1,this._rbkError=null,this.requestUpdate()};this._onRollbackSubmit=async()=>{if(this._rbkPending)return;let e=this._rbkUuid,t=this._rbkTargetV,r=this._rbkExpectV,a=this._rollbackDialogEl();if(e===null||t===null||r===null){this._rbkStale=!0,this._rbkError=null,this.requestUpdate(),this.updateComplete.then(()=>a?.close());return}this._rbkPending=!0,this._rbkError=null,this._rbkStale=!1,this.requestUpdate();let l;try{await Wi(this.hass,e,t,r),l={ok:!0}}catch(u){l={ok:!1,code:w(u)}}if(this._devSelected!==e)return;let c=ka(l);this._rbkPending=!1,c.toastKey!==null&&this._showToastText(i(this._lang,c.toastKey,{v:t})),this._rbkError=c.alertKey!==null?i(this._lang,c.alertKey,{code:c.code??"unknown"}):null,this._rbkStale=c.focus==="versions-stale",this.requestUpdate(),c.closeDialog&&this.updateComplete.then(async()=>{if(a?.close(),c.focus==="versions-stale"){this._focusRollbackBanner();return}this._devDetailRequestedFor=null,await this._loadDevices(),this.updateComplete.then(()=>this._focusVersionsHeading())})};this._onRollbackReload=()=>{this._rbkStale=!1,this._rbkError=null,this._devDetailRequestedFor=null,this._loadDevices().then(()=>{this.updateComplete.then(()=>{this._devSelected!==null?this._focusVersionsHeading():this._focusDeviceList()})})};this._onDeviceRenameOpen=()=>{let e=this._devDetail,t=e?.name_expect??null;e===null||t===null||this.hass.connected!==!0||(this._devRenameUuid=e.device.uuid,this._devRenameExpect=t,this._devRenamePending=!1,this._devRenameError=null,this._devRenameConflict=!1,this.requestUpdate(),this.updateComplete.then(()=>this._deviceRenameDialogEl()?.open()))};this._onDeviceRenameCancel=()=>{this._devRenamePending=!1,this._devRenameError=null,this.requestUpdate()};this._onDeviceRenameSubmit=async e=>{if(this._devRenamePending)return;let t=this._devRenameUuid,r=this._devRenameExpect,a=this._deviceRenameDialogEl();if(t===null||r===null){this._devRenameConflict=!0,this._devRenameError=null,this.requestUpdate(),this.updateComplete.then(()=>a?.close());return}let l=String(e.detail?.name??"");this._devRenamePending=!0,this._devRenameError=null,this._devRenameConflict=!1,this.requestUpdate();let c;try{await Gi(this.hass,t,l,r),c={ok:!0}}catch(p){c={ok:!1,code:w(p)}}if(this._devSelected!==t)return;let u=xa(c);if(this._devRenamePending=!1,u.fieldError){a?.showNameInvalid?.(),this.requestUpdate();return}if(u.banner){this._devRenameConflict=!0,this._devRenameError=null,this.requestUpdate(),this.updateComplete.then(()=>{a?.close(),this._focusRenameBanner()});return}if(u.alertKey!==null){this._devRenameError=i(this._lang,u.alertKey,{code:u.code??"unknown"}),this.requestUpdate();return}u.toastKey!==null&&this._showToastText(i(this._lang,u.toastKey)),this._devDetailRequestedFor=null,this.updateComplete.then(async()=>{a?.close(),await this._loadDevices(),this.updateComplete.then(()=>this._focusRenameOpen())})};this._onDeviceRenameReload=()=>{this._devRenameConflict=!1,this._devRenameError=null,this._devDetailRequestedFor=null,this._loadDevices().then(()=>{this.updateComplete.then(()=>{this._devSelected!==null?this._focusRenameOpen():this._focusDeviceList()})})};this._onBackfillOpen=async()=>{let e=this._devSelected;if(e===null||this._bkfPending!==null||this.hass.connected!==!0)return;let t=this._bkfState?.preview??null;if(t!==null){this._openBackfillDialog(e,t.expect);return}this._bkfPending="start",this._bkfDialogError=null,this._bkfRefusal=null,this._bkfStale=!1,this._bkfRemoveStale=!1,this._bkfUuid=e,this._bkfExpect=null,this._bkfAck=!1,this.requestUpdate();let r;try{r=await ps(this.hass,e)}catch(a){r={ok:!1,refused:{code:w(a),details:{}}}}if(this._bkfPending=null,this._devSelected===e){if(!r.ok){this._bkfRefusal=r.refused.code,this.requestUpdate(),this.updateComplete.then(()=>this._focusBackfillRefusalBanner());return}this._bkfState={uuid:e,job:r.job,preview:null,record:null},this.requestUpdate(),this.updateComplete.then(()=>this._backfillDialogEl()?.open()),this._scheduleBackfillPoll()}};this._onBackfillReview=()=>{let e=this._devSelected,t=this._bkfState?.preview??null;e===null||t===null||this.hass.connected!==!0||this._openBackfillDialog(e,t.expect)};this._onBackfillRerun=()=>{this._onBackfillOpen()};this._onBackfillRetry=()=>{this._onBackfillOpen()};this._onBackfillCancel=async()=>{let e=this._devSelected;if(!(e===null||this._bkfPending!==null||this.hass.connected!==!0)){this._bkfPending="cancel",this._bkfRefusal=null,this.requestUpdate();try{await ms(this.hass,e)}catch(t){if(this._bkfPending=null,this._devSelected!==e)return;let r=i(this._lang,"error.generic",{code:w(t)});this._backfillDialogEl()?.isOpen===!0?this._bkfDialogError=r:this._showToastText(r),this.requestUpdate();return}this._bkfPending=null,this._devSelected===e&&(this._showToastText(i(this._lang,"toast.bkf_cancelled")),this._devDetailRequestedFor=null,await this._loadBackfillState(e),this.updateComplete.then(()=>{this._backfillDialogEl()?.close(),this._focusDeviceName()}))}};this._onBackfillDialogCancel=()=>{this._bkfExpect=null,this._bkfUuid=null,this._bkfAck=!1,this._bkfDialogError=null,this.requestUpdate()};this._onBackfillReload=()=>{this._bkfStale=!1,this._bkfRemoveStale=!1,this._bkfDialogError=null,this._devDetailRequestedFor=null,this._loadDevices().then(()=>{let e=this._devSelected;e!==null&&this._loadBackfillState(e),this.updateComplete.then(()=>{this._devSelected!==null?this._focusDeviceName():this._focusDeviceList()})})};this._onBackfillSubmit=async e=>{if(this._bkfPending!==null)return;let t=this._bkfUuid,r=this._bkfExpect,a=e.detail?.acknowledge===!0,l=this._backfillDialogEl();if(t===null||r===null){this._bkfStale=!0,this._bkfDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>l?.close());return}this._bkfPending="write",this._bkfDialogError=null,this._bkfStale=!1,this.requestUpdate();let c;try{c=await hs(this.hass,t,r,a)}catch(p){if(this._bkfPending=null,this._devSelected!==t)return;let f=w(p);f==="conflict"?(this._bkfStale=!0,this._bkfDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>{l?.close(),this._focusBackfillStaleBanner()})):(this._bkfDialogError=i(this._lang,"error.generic",{code:f}),this.requestUpdate());return}if(this._bkfPending=null,this._devSelected!==t)return;if(!c.ok){this._bkfDialogError=i(this._lang,_t(c.refused.code),c.refused.details),this.requestUpdate();return}let u=this._devDetail?.device.name??i(this._lang,"candidate.unnamed");this._showToastText(i(this._lang,"toast.bkf_written",{name:u})),this._bkfExpect=null,this._bkfUuid=null,this._bkfAck=!1,this._devDetailRequestedFor=null,this.updateComplete.then(()=>l?.close()),await this._loadDevices(),await this._loadBackfillState(t),this.updateComplete.then(()=>this._focusDeviceName())};this._onBackfillRemoveOpen=()=>{let e=this._bkfState?.record??this._devDetail?.backfill?.record??null;e===null||this.hass.connected!==!0||(this._bkfWrittenAt=e.written_at,this._bkfDialogError=null,this._bkfRemoveStale=!1,this.requestUpdate(),this.updateComplete.then(()=>this._backfillRemoveDialogEl()?.open()))};this._onBackfillRemoveSubmit=async()=>{if(this._bkfPending!==null)return;let e=this._devSelected,t=this._bkfWrittenAt,r=this._backfillRemoveDialogEl();if(e===null||t===null){this._bkfRemoveStale=!0,this._bkfDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>r?.close());return}this._bkfPending="remove",this._bkfDialogError=null,this._bkfRemoveStale=!1,this.requestUpdate();let a;try{a=await gs(this.hass,e,t)}catch(c){if(this._bkfPending=null,this._devSelected!==e)return;w(c)==="conflict"?(this._bkfRemoveStale=!0,this._bkfDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>{r?.close(),this._focusBackfillStaleBanner()})):(this._bkfDialogError=i(this._lang,"error.generic",{code:w(c)}),this.requestUpdate());return}if(this._bkfPending=null,this._devSelected!==e)return;if(!a.ok){this._bkfDialogError=i(this._lang,_t(a.refused.code),a.refused.details),this.requestUpdate();return}this._bkfWrittenAt=null;let l=this._devDetail?.device.name??i(this._lang,"candidate.unnamed");this._showToastText(i(this._lang,"toast.bkf_removed",{name:l})),this._devDetailRequestedFor=null,this.updateComplete.then(()=>r?.close()),await this._loadDevices(),await this._loadBackfillState(e),this.updateComplete.then(()=>this._focusDeviceName())};this._onBackfillRemoveDialogCancel=()=>{this._bkfWrittenAt=null,this._bkfDialogError=null,this.requestUpdate()};this._onUploadConsent=async()=>{let e=this._shareState;if(this._uploadConsentPending||this._uploadRevokePending||this.hass.connected!==!0||e===null)return;this._shareClearFailures(),this._uploadBanner=null,this._uploadConsentPending=!0,this.requestUpdate();let t=!1;try{let r=await _s(this.hass,{consent_text_version:1,schema_version:e.upload.schema_version,host:e.upload.endpoint_host});r.ok?(t=!0,this._shareState={...this._shareState??e,upload:r.upload}):r.refused.code==="consent_mismatch"?this._uploadRaiseBanner("banner.upload_consent_mismatch",{},!0):this._shareFail(r.refused.code)}catch(r){this._shareFail(w(r))}await this._loadShareState({busy:!1,quiet:!0}),this._uploadConsentPending=!1,this.requestUpdate(),t&&(this._showToastText(i(this._lang,"toast.upload_consented")),this._focusUploadHeading())};this._onUploadRevoke=async()=>{let e=this._shareState;if(this._uploadConsentPending||this._uploadRevokePending||this.hass.connected!==!0||e===null)return;this._shareClearFailures(),this._uploadBanner=null,this._uploadAttempt=null,this._uploadRevokePending=!0,this.requestUpdate();let t=!1;try{let r=await bs(this.hass);r.ok?(t=!0,this._shareState={...this._shareState??e,upload:r.upload}):this._shareFail(r.refused.code)}catch(r){this._shareFail(w(r))}await this._loadShareState({busy:!1,quiet:!0}),this._uploadRevokePending=!1,this.requestUpdate(),t&&(this._showToastText(i(this._lang,"toast.upload_withdrawn")),this._focusUploadHeading())};this._onUploadNow=async()=>{let e=this._shareState;if(this._uploadNowPending||this._uploadConsentPending||this._uploadRevokePending||this._uploadSchedulePending||this.hass.connected!==!0||e===null||e.build===null||!Ge(e,j(e),!0).enabled)return;let t=e.build.build_id;this._shareClearFailures(),this._uploadBanner=null,this._uploadAttempt={prevAttemptMs:e.upload.status?.last_attempt_ms??null,accepted:!1},this._uploadNowPending=!0,this.requestUpdate();let r=!1;try{let a=await ws(this.hass,t);if(a.ok){r=!0,this._uploadAttempt!==null&&(this._uploadAttempt={...this._uploadAttempt,accepted:!0}),this._shareRequestSeq+=1;let l=this._shareState??e;this._shareState={...l,upload:{...l.upload,job:a.job}}}else{this._uploadAttempt=null;let l=a.refused.code;this._uploadRaiseBanner(Qs(l),{code:l},l==="consent_mismatch")}}catch(a){this._uploadAttempt=null,this._shareFail(w(a))}if(this._uploadNowPending=!1,this.requestUpdate(),r){this._scheduleSharePoll();return}await this._loadShareState({busy:!1,quiet:!0})};this._onUploadSchedule=async e=>{let t=this._shareState;if(this._uploadSchedulePending||this._uploadConsentPending||this._uploadRevokePending||this._uploadNowPending||this.hass.connected!==!0||t===null)return;let r=e.detail?.enabled===!0;this._shareClearFailures(),this._uploadBanner=null,this._uploadSchedulePending=!0,this.requestUpdate();let a=!1;try{let l=await ys(this.hass,r);l.ok?(a=!0,this._shareState={...this._shareState??t,upload:l.upload}):this._shareFail(l.refused.code)}catch(l){this._shareFail(w(l))}if(await this._loadShareState({busy:!1,quiet:!0}),this._uploadSchedulePending=!1,this.requestUpdate(),a){let l=this._lang;this._showToastText(r?i(l,"toast.upload_schedule_on",{when:x(this._shareState?.upload.status?.next_at_ms,this.hass.config.time_zone,l)??i(l,"common.na")}):i(l,"toast.upload_schedule_off"))}};this._onShareRetry=()=>{this._loadShareState()};this._onShareReload=()=>{this._actionError=null,this._shareOwnsActionError=!1,this._loadShareState().then(e=>{e&&(this._shareConflict=!1,this.requestUpdate(),this.updateComplete.then(()=>{this.renderRoot.querySelector("pg-tabs")?.shadowRoot?.querySelector("#tab-share")?.focus()}))})};this._onShareConsent=async e=>{if(this._shareConsentPending||this.hass.connected!==!0)return;let t=e.detail?.window===!0,r=this._shareState?.upload.consent!=null;this._shareClearFailures(),this._shareConsentPending=!0,this.requestUpdate();let a=!1;try{await Bs(this.hass,t);let l=this._shareState;l!==null&&(this._shareState={...l,consent:{...l.consent,window:t}})}catch(l){a=!0,this._shareFail(w(l))}await this._loadShareState({busy:!1,quiet:!0}),this._shareConsentPending=!1,this.requestUpdate(),a||this._showToastText(i(this._lang,r?t?"toast.share_consent_on_paused":"toast.share_consent_off_paused":t?"toast.share_consent_on":"toast.share_consent_off"))};this._onShareCategory=async e=>{if(this._shareCategoryPending||this.hass.connected!==!0)return;let t=e.detail;if(!t)return;let r=this._lang,l=this._shareState?.rows.find(u=>u.kind===t.kind&&u.id===t.id)?.name??i(r,"candidate.unnamed");this._shareClearFailures(),this._shareCategoryPending=!0,this.requestUpdate();let c="ok";try{await Vs(this.hass,{kind:t.kind,id:t.id,category:t.category,expect:t.expect})}catch(u){let p=w(u);p==="conflict"?c="conflict":(c="error",this._shareFail(p))}if(await this._loadShareState({busy:!1,quiet:c!=="ok"}),this._shareCategoryPending=!1,this.requestUpdate(),c==="conflict"){this._shareRaiseConflict();return}if(c==="ok"){let u=Ue.includes(t.category)?i(r,`share.category.${t.category}`):i(r,"share.category.unrecognised",{code:t.category});this._showToastText(i(r,"toast.share_category",{name:l,category:u}))}this._focusShareCategory(t.kind,t.id)};this._onShareBuild=async()=>{let e=this._shareState;if(!(e===null||this.hass.connected!==!0||this._shareStatus==="building"||e.job?.state==="running")){this._shareClearFailures(),this._shareAttempt={sawRunning:!1},this._shareStatus="building",this.requestUpdate();try{let t=await vs(this.hass);if(t.ok){this._shareState={...this._shareState??e,job:t.job},this._shareAttempt!==null&&t.job.state==="running"&&(this._shareAttempt.sawRunning=!0),this.requestUpdate(),this._scheduleSharePoll();return}this._shareStatus=null,this._shareAttempt=null;let r=t.refused.code;this._shareRaiseRefusal(_n(r),r,t.refused.details?.limit_bytes??this._shareState?.limit_bytes)}catch(t){this._shareStatus=null,this._shareAttempt=null,this._shareFail(w(t))}await this._loadShareState({busy:!1,quiet:!0})}};this._onShareDownload=async()=>{if(this._shareDownloadPending||this.hass.connected!==!0)return;let e=this._shareState;if(e===null||e.build===null||j(e)!=="ready")return;let t=e.build.build_id,r=this._lang;this._shareClearFailures(),this._shareDownloadPending=!0,this.requestUpdate();let a=!1;try{let l=await Hs(this.hass,t);if(l.status===200&&l.blob!==null){let c=mt(t);this.saveShareBlob(l.blob,c),this._showToastText(i(r,"toast.share_downloaded",{file:c}))}else l.status===404?a=await this._loadShareState({busy:!1}):l.status===409?(this._shareRaiseRefusal("banner.share_corrupt",l.code,null),await this._loadShareState({busy:!1,quiet:!0})):l.status===401||l.status===403?this._shareLoad="forbidden":this._shareFail(String(l.status))}catch(l){this._shareFail(w(l))}this._shareDownloadPending=!1,this.requestUpdate(),a&&this._focusShareBuild()};this._onShareCopied=e=>{let t=e.detail?.ok===!0;this._showToastText(i(this._lang,t?"toast.share_sha_copied":"toast.share_sha_copy_failed"))};this._onReviewMergeDeviceOpen=()=>{let e=this._detail?.candidate??null;e!==null&&(this._reviewMergeTarget=e,this._reviewMergeOpen=!0,this._reviewMergePending=!1,this._reviewMergeError=null,this._reviewMergeConflict=!1,this.requestUpdate(),this.updateComplete.then(()=>this._reviewMergeDialogEl()?.open()))};this._onReviewMergeCancel=()=>{this._reviewMergeOpen=!1,this._reviewMergePreselect=null,this._reviewMergeError=null,this.requestUpdate()};this._onReviewMergeSubmit=async e=>{let t=e.detail?.target??null,r=this._reviewMergeTarget;if(this._reviewMergePending)return;this._reviewMergePreselect=null;let a=this._reviewMergeDialogEl();if(r===null||t===null){this._reviewMergeOpen=!1,this._reviewMergeConflict=!0,this.requestUpdate(),this.updateComplete.then(()=>a?.close());return}this._reviewMergePending=!0,this._reviewMergeError=null,this._reviewMergeConflict=!1,this._actionError=null,this._actionPreviousIds=(this._rows??[]).map(l=>l.signature_id),this._actionRemovedId=r.signature_id,this.requestUpdate();try{await cn(this.hass,t.uuid,t.expect_v,[{signature_id:r.signature_id,expect:r.expect}]),this._reviewMergePending=!1,this._reviewMergeOpen=!1;let l=r.name||i(this._lang,"candidate.unnamed"),c=t.name||i(this._lang,"candidate.unnamed");this.requestUpdate(),this.updateComplete.then(async()=>{a?.close(),this._showMergeStartedDeviceToast(l,c,t.uuid),await this._loadList(!0)==="ok"&&await this._afterActionApply("merge")})}catch(l){this._reviewMergePending=!1;let c=w(l);c==="conflict"?(this._reviewMergeOpen=!1,this._reviewMergeConflict=!0,this._reviewMergeError=null,this.requestUpdate(),this.updateComplete.then(()=>{a?.close(),this._focusReviewMergeBanner()})):(this._reviewMergeError=i(this._lang,"error.generic",{code:c}),this.requestUpdate())}};this._openDeviceFromToast=e=>{this._tab="devices",this._devConflict=!1,this._devProposalConflict=!1,this._devMergeConflict=!1,this._devSelected=e,this.requestUpdate(),this._loadDevices().then(()=>{this._ensureDeviceDetail(),this.updateComplete.then(()=>this._focusDeviceName())})};this._onReviewMergeReload=()=>{this._reviewMergeConflict=!1,this._reviewMergeError=null,this._onReloadList()};this._onOccurrenceDismiss=e=>{let t=e.detail;if(t.plug_labelled){this._openOccurrenceConfirm(t);return}this._dismissOccurrence(t,!1)};this._onOccDialogSubmit=()=>{this._submitOccurrenceConfirm()};this._onOccDialogCancel=()=>{this._occDialogDetail=null,this._occDialogTarget=null,this._occDialogError=null,this.requestUpdate()};this._onOccurrenceRestore=e=>{let t=e.detail.id;this._restoreFromList(t)};this._onOccurrenceReload=()=>{this._occConflict=!1,this._occPendingStart=null,this._rereadOpenDetail().then(()=>{this.updateComplete.then(()=>{this._occurrenceTarget()!==null?this._focusRunsHeading():this._listEl()?.focusHeading()})})};this._onBannerReload=()=>{if(this._tab==="devices"){this._devConflict=!1,this._devDetailError=null,this._devDetailRequestedFor=null,this._loadDevices();return}if(this._tab==="capture"){this._captureConflict=!1,v.capture={...v.capture,previewError:null,createError:null},this._loadCapture();return}this._onReloadList()};this._onRetryDevices=()=>{this._loadDevices()};this._onRetryReport=()=>{this._loadReport()};this._onSelect=e=>{let t=e.detail;typeof t!="string"||!t||t===this._selected||(this._comparing&&this._closeCompare(),this._clearDetail(),this._selected=t,this._wide||this._pushDetailHistory(),this._ensureDetail(),this.requestUpdate())};this._onBack=()=>{if(this._comparing){this._closeCompare(),this.requestUpdate();return}this._leaveNarrowDetail()};this._onRetryDetail=()=>{this._detailLoading||(this._detailError=null,this._actionError=null,this._detailRequestedFor=null,this._ensureDetail())};this._onReloadList=async()=>{this._detailError=null,this._actionError=null;let e=this._pushedHistory&&!this._wide,t=await this._loadList(!0);if(await this.updateComplete,t!=="ok")return;e&&this._selected===null&&(this._clearDetail(),this.requestUpdate(),history.back());let a=this.renderRoot.querySelector("pg-banner.conflict")?.shadowRoot?.querySelector(".action");if(a){a.focus();return}if(this._selected!==null){this._listEl()?.focusRow(this._selected);return}this._listEl()?.focusHeading()};this._onAction=e=>{let t=e.detail;if(t==="compare"){this._onCompareAction();return}if(t==="compare-resembles"){let r=this._detail?.candidate??null,a=r?.resembles?.uuid??null;r!==null&&a!==null&&this._openCompare({kind:"candidate",id:r.signature_id,name:r.name,type:r.kind==="program"?"program":"switched"},{kind:"device",id:a});return}if(t==="merge-device"){this._reviewMergePreselect=null,this._onReviewMergeDeviceOpen();return}if(t==="merge-resembles"){let r=this._detail?.candidate?.resembles?.uuid??null;r!==null&&(this._reviewMergePreselect=r,this._onReviewMergeDeviceOpen());return}t!=="rename"&&t!=="confirm"&&t!=="merge"&&t!=="dismiss"||(this._dialog=t,this._dialogTarget=this._detail?.candidate??null,this._dialogPending=!1,this._dialogError=null,this.requestUpdate(),this.updateComplete.then(()=>this._dialogEl()?.open()))};this._onDialogCancel=()=>{this._dialog=null,this._dialogTarget=null,this._dialogError=null,this.requestUpdate()};this._onDialogSubmit=async e=>{let t=e.detail,r=this._dialog;if(r===null||this._dialogPending)return;let a=this._dialogTarget;if(!a){let u=this._dialogEl();this._dialog=null,this._dialogTarget=null,this._dialogError=null,this._detailError="conflict",this.requestUpdate(),this.updateComplete.then(()=>u?.close());return}this._dialogPending=!0,this._dialogError=null,this._actionError=null,this._actionPreviousIds=(this._rows??[]).map(u=>u.signature_id),this._actionRemovedId=a.signature_id,this.requestUpdate();let l=null,c;try{r==="rename"?(c=t.name??"",await Xi(this.hass,a,t.name??"")):r==="confirm"?(c=t.name??"",await Ji(this.hass,a,t.name??"",t.override===!0)):r==="merge"?(c=this._detailName(this._lang),await es(this.hass,a,t.sources??[])):(c=this._detailName(this._lang),await Qi(this.hass,a))}catch(u){l=w(u),c=""}finally{this._dialogPending=!1}this._applyActionOutcome(l,r,c)};this._onTrainingToast=e=>{this._showToastText(i(this._lang,e.detail.key,e.detail.params))};this._onSettingsToast=e=>{this._showToastText(i(this._lang,e.detail.key,e.detail.params))};this._onTrainingNavigate=e=>{e.detail==="devices-report"&&this._openDevicesReport()}}static{this.properties={hass:{attribute:!1},narrow:{type:Boolean},route:{attribute:!1},panel:{attribute:!1}}}static{this.styles=[m,h`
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
    `]}_setupPanel(){window.addEventListener("popstate",this._onPopState),document.addEventListener("visibilitychange",this._onVisibility);let e=this.renderRoot.querySelector(".body");this._observer||e&&typeof ResizeObserver<"u"&&(this._setWide(e.getBoundingClientRect().width>=Xo),this._observer=new ResizeObserver(t=>{let r=t[0]?.contentRect.width??0;this._setWide(r>=Xo)}),this._observer.observe(e))}_teardownPanel(){this._observer?.disconnect(),this._observer=null,window.removeEventListener("popstate",this._onPopState),document.removeEventListener("visibilitychange",this._onVisibility),this._stopCapturePoll()}connectedCallback(){super.connectedCallback(),this._setupPanel(),this._scheduleSharePoll()}firstUpdated(){this._setupPanel()}updated(){this._setupPanel();let e=this.hass?.themes?.darkMode;if(typeof e=="boolean"){let t=e?"dark":"light";this.style.colorScheme!==t&&(this.style.colorScheme=t)}}disconnectedCallback(){super.disconnectedCallback(),this._teardownPanel(),this._stopBackfillPoll(),this._stopSharePoll()}_clearDetail(){this._detail=null,this._detailLoading=!1,this._detailError=null,this._detailRequestedFor=null,this._occPendingStart=null,this._occPendingRestore=null,this._occConflict=!1,this._pushedHistory=!1}_setWide(e){if(e!==this._wide){if(this._wide=e,e){this._pushedHistory=!1,this._selected===null&&this._rows&&this._rows.length>0&&(this._selected=this._rows[0].signature_id,this._ensureDetail());let t=v.devices.rows;this._devSelected===null&&t&&t.length>0&&(this._devSelected=t[0].uuid,this._ensureDeviceDetail())}else this._clearDetail(),this._selected=null,this._clearDeviceDetail(),this._devSelected=null;this.requestUpdate()}}willUpdate(e){if(e.has("hass")&&this.hass){this._lang=ct(this.hass.language),this.setAttribute("lang",this._lang),v.hass=this.hass;let t=this.hass.connected===!0;this._requested?t&&!this._wasConnected&&(this._loadInfo(),this._loadList(),this._loadDevices(),this._loadReport(),this._loadCapture(),this._loadResidual(),this._tab==="share"&&this._loadShareState({busy:!1})):(this._requested=!0,this._loadInfo(),this._loadList(),this._loadDevices(),this._loadReport(),this._loadCapture(),this._loadResidual()),this._wasConnected=t}this.hass&&this._applyRoute()}async _loadInfo(){let e=++this._infoRequestSeq;try{let t=await Hi(this.hass);if(e!==this._infoRequestSeq)return;this._info=t}catch{if(e!==this._infoRequestSeq)return;this._info=null}this.requestUpdate()}async _loadList(e=!1){let t=++this._listRequestSeq;this._loading=!0,this._error=null,this._actionError=null,this.requestUpdate();try{let r=await Zi(this.hass);if(t!==this._listRequestSeq)return"superseded";let a=r.candidates.map(c=>c.signature_id),l=this._selected;return this._rows===null?this._selected=wn(a,this._wide):this._selected=yn(this._selected,a,this._wide).select,l!==null&&l!==this._selected&&this._tab!=="devices"&&this._settleOccurrenceTransients(),this._rows=r.candidates,this._total=r.total,this._truncated=r.truncated,this._orphanCount=r.orphan_count,this._mergeTargets=r.merge_targets??[],this._mergeHiddenN=r.merge_hidden_n??0,this._selected===null?this._clearDetail():(this._detail!==null&&this._detail.candidate.signature_id!==this._selected&&(this._detail=null,this._detailError=null,this._detailRequestedFor=null),e&&(this._detailRequestedFor=null),this._ensureDetail()),"ok"}catch(r){if(t!==this._listRequestSeq)return"superseded";let a=J(r);return qa(this._rows!==null)==="action_error_banner"?this._actionError=a:this._error=a,"failed"}finally{t===this._listRequestSeq&&(this._loading=!1,this.requestUpdate())}}_ensureDetail(){let e=this._selected;e===null||this._detailRequestedFor===e||(this._detailRequestedFor=e,this._loadDetail(e))}async _loadDetail(e){let t=++this._detailRequestSeq;this._detailLoading=!0,this._detailError=null,this.requestUpdate();try{let r=await Yi(this.hass,e);if(t!==this._detailRequestSeq)return;this._selected===e&&(this._detail=r,this._actionError=null)}catch(r){if(t!==this._detailRequestSeq)return;if(this._selected===e){let a=w(r);a==="conflict"?this._detailError=a:this._detail!==null?this._actionError=a:this._detailError=a}}finally{t===this._detailRequestSeq&&(this._detailLoading=!1,this.requestUpdate())}}async _loadDevices(){let e=++this._devRequestSeq,t=v.devices.rows!==null;v.devices={rows:v.devices.rows,loading:!0,error:null},this.requestUpdate();try{let r=await Ni(this.hass);if(e!==this._devRequestSeq)return;let a=r.devices.map(c=>c.uuid),l=this._devSelected;t?this._devSelected!==null&&(this._devSelected=yn(this._devSelected,a,this._wide).select):this._devSelected=wn(a,this._wide),v.devices={rows:r.devices,loading:!1,error:null},this._devSelected===null?this._clearDeviceDetail():(t&&l!==null&&l!==this._devSelected&&(this._settleProposalTransients(),this._tab==="devices"&&this._settleOccurrenceTransients()),this._tab==="devices"&&this._ensureDeviceDetail()),t&&l!==null&&l!==this._devSelected&&this.updateComplete.then(()=>this._focusDeviceList())}catch(r){if(e!==this._devRequestSeq)return;v.devices={rows:v.devices.rows,loading:!1,error:J(r)}}this.requestUpdate()}async _loadReport(){let e=++this._reportRequestSeq;this._reportLoading=!0,this._reportError=null,this.requestUpdate();try{let t=await ut(this.hass);if(e!==this._reportRequestSeq)return;this._report=t}catch(t){if(e!==this._reportRequestSeq)return;this._reportError=J(t)}finally{e===this._reportRequestSeq&&(this._reportLoading=!1,this.requestUpdate())}}_candidatePicks(){return(this._rows??[]).map(e=>({kind:"candidate",id:e.signature_id,name:e.name,type:e.kind==="program"?"program":"switched"}))}_devicePicks(){return(v.devices.rows??[]).map(e=>({kind:"device",id:e.uuid,name:e.name,type:e.kind==="program"?"program":"switched"}))}_pickFor(e){return[...this._candidatePicks(),...this._devicePicks()].find(r=>r.kind===e.kind&&r.id===e.id)??null}_compareDialogEl(){return this.renderRoot.querySelector("pg-compare-dialog")}async _loadCompare(){let e=this._compareA,t=this._compareB;if(e===null||t===null)return;let r=++this._compareRequestSeq;this._compareLoading=!0,this._compareError=null,this.requestUpdate();try{let a=await Ki(this.hass,{kind:e.kind,id:e.id},{kind:t.kind,id:t.id});if(r!==this._compareRequestSeq)return;this._compareData=a}catch(a){if(r!==this._compareRequestSeq)return;let l=w(a);l==="conflict"?(this._closeCompare(),this._tab==="devices"?this._devConflict=!0:this._detailError="conflict"):this._compareError=l}finally{r===this._compareRequestSeq&&(this._compareLoading=!1,this.requestUpdate())}}_closeCompare(){this._compareOpener=null,this._comparePreselect=null,this._compareA=null,this._compareB=null,this._compareData=null,this._compareLoading=!1,this._compareError=null}_stubSide(e){return{kind:e.kind,id:e.id,name:e.name,type:e.type,state:"",n_runs:null,step_w:null,dur_s:null,wh_per_run:null,wh_per_day:null,runs_per_day:null,gap_s:null,tod:null,weekdays:[],trace:null}}_compareView(){return this._compareA===null||this._compareB===null?null:{a:this._compareData?.a??this._stubSide(this._compareA),b:this._compareData?.b??this._stubSide(this._compareB),diff:this._compareData?.diff??null,stepComparable:this._compareData?.step_comparable??!0,loading:this._compareLoading,error:this._compareError}}get _comparing(){return this._compareA!==null}_captureStateValue(){if(this._capture?.open)return this._capture.open.state;let e=this._capture?.latest;return e&&(e.state==="failed"||e.state==="cancelled"||e.state==="interrupted")?e.state:"idle"}_captureCanStart(){return this._capture?.open==null&&na(v.capture.target,v.capture.newName)}async _loadCapture(){let e=++this._captureRequestSeq;this._captureLoading=!0,this._captureError=null,this.requestUpdate();try{let t=await ts(this.hass);if(e!==this._captureRequestSeq)return;this._capture=t,this._captureConflict=!1,this._reconcileCaptureTarget(t),this._loadCaptureTrace()}catch(t){if(e!==this._captureRequestSeq)return;this._captureError=J(t)}finally{e===this._captureRequestSeq&&(this._captureLoading=!1,this.requestUpdate(),this._scheduleCapturePoll())}}_reconcileCaptureTarget(e){let t=v.capture.target;if(t===null||t.kind==="new_device"){this._captureTargetGone=!1;return}if((t.kind==="candidate"?e.targets.candidates:e.targets.devices).some(a=>a.id===t.id)){this._captureTargetGone=!1;return}v.capture.target=null,this._captureTargetGone=!0}_loadCaptureTrace(){let e=this._capture?.latest??null;if(!(e!==null&&e.rise_ms!==null&&e.fall_ms!==null)||e===null){this._captureTrace=null,this._captureTraceFor=null,this._captureTraceLoading=!1;return}let r=e.capture_id??"";if(r===""){this._captureTrace=null,this._captureTraceFor=null;return}if(r===this._captureTraceFor)return;this._captureTraceFor=r;let a=++this._captureTraceSeq;this._captureTraceLoading=!0,this.requestUpdate(),ss(this.hass,r).then(l=>{a===this._captureTraceSeq&&(this._captureTrace=l)}).catch(()=>{a===this._captureTraceSeq&&(this._captureTrace={ok:!0,state:"error",trace:null},this._captureTraceFor=null)}).finally(()=>{a===this._captureTraceSeq&&(this._captureTraceLoading=!1,this.requestUpdate())})}_scheduleCapturePoll(){this._stopCapturePoll(),ra(this._capture?.open?.state??null,this.hass.connected===!0,this._captureVisible)&&(this._capturePoll=window.setTimeout(()=>{this._capturePoll=null,this._loadCapture()},1e4))}_stopCapturePoll(){this._capturePoll!==null&&(window.clearTimeout(this._capturePoll),this._capturePoll=null)}async _loadResidual(){let e=v.residual,t=++this._residualSeq;this._residualLoading=!0,this._residualError=null,this.requestUpdate();try{let r=await ls(this.hass,e.rangeS,e.endMs??void 0);if(t!==this._residualSeq)return;if(r.state==="error"){this._residualError="unknown";return}v.residual={...e,answer:r}}catch(r){if(t!==this._residualSeq)return;this._residualError=J(r)}finally{t===this._residualSeq&&(this._residualLoading=!1,this.requestUpdate())}}_currentPreviewKey(){return bn(v.draft,v.capture.target)}_previewStale(){return ia(v.capture.previewKey,this._currentPreviewKey())}_previewReasonText(){let e=sa(v.capture.target,v.draft,this.hass.connected===!0);return e===null?null:i(this._lang,e)}_createReady(){return aa(v.capture.preview?.verdict??null,this._previewStale(),v.capture.creating,this.hass.connected===!0,v.capture.target,v.capture.newName)}_captureTargetName(e){return e===null?i(this._lang,"candidate.unnamed"):e.kind==="new_device"?v.capture.newName||i(this._lang,"candidate.unnamed"):(e.kind==="candidate"?this._capture?.targets.candidates:this._capture?.targets.devices)?.find(r=>r.id===e.id)?.name??i(this._lang,"candidate.unnamed")}async _runPreview(){let e=v.capture.target,t=v.draft;if(e===null||t===null||v.capture.previewLoading)return;let r=e.kind==="new_device"?v.capture.newName:e.id,a=++this._previewSeq;v.capture={...v.capture,previewLoading:!0,previewError:null,createError:null,saved:null,resnap:!1},this.requestUpdate();let l=null,c=null;try{l=await ds(this.hass,t,e.kind,r)}catch(p){c=p}if(a!==this._previewSeq)return;if(v.capture={...v.capture,previewLoading:!1},c!==null){if(this._previewErrCode=null,J(c)==="conflict"){this._captureConflict=!0,this._loadCapture(),this.requestUpdate();return}v.capture={...v.capture,previewError:i(this._lang,"error.generic",{code:w(c)})},this.requestUpdate();return}let u=l;if(!u.ok){let p=ft(u.refused.code);this._previewErrCode=u.refused.code,v.capture={...v.capture,previewError:p!==null?i(this._lang,p,u.refused.details):i(this._lang,"error.generic",{code:u.refused.code})},this.requestUpdate();return}this._previewErrCode=null,v.capture={...v.capture,preview:u.preview,previewKey:bn(t,e),previewError:null,resnap:!1},this.requestUpdate(),await this.updateComplete,this._focusPreviewHeading()}async _runCreate(){let e=v.capture.target,t=v.draft,r=v.capture.preview;if(e===null||t===null||r===null||v.capture.creating)return;let a=e.kind==="new_device"?v.capture.newName:e.id,l=this._captureTargetName(e);v.capture={...v.capture,creating:!0,createError:null},this.requestUpdate();let c=null,u=null;try{c=await cs(this.hass,t,e.kind,a,{rise_ms:r.rise_ms,fall_ms:r.fall_ms})}catch(f){u=f}let p=oa(c,u);if(p.kind==="saved"){v.capture={...v.capture,creating:!1,saved:{name:l},preview:null,previewKey:null,createError:null,resnap:!1},this.requestUpdate(),await this.updateComplete,this.renderRoot.querySelector("pg-toast")?.show(i(this._lang,"toast.capture_created",{name:l})),this._loadCapture(),this._focusSaved();return}if(p.kind==="resnap"){v.capture={...v.capture,creating:!1,preview:p.preview,previewKey:this._currentPreviewKey(),resnap:!0,createError:null},this.requestUpdate(),await this.updateComplete,this._focusResnap();return}if(p.kind==="conflict"){v.capture={...v.capture,creating:!1},this._captureConflict=!0,this._loadCapture(),this.requestUpdate();return}v.capture={...v.capture,creating:!1,createError:i(this._lang,p.key,p.params)},this.requestUpdate()}_previewHeadingEl(){return this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot?.querySelectorAll("pg-capture-result")?.[1]?.shadowRoot?.querySelector("#pg-preview-heading")}_focusPreviewHeading(){let e=this._previewHeadingEl();e&&(e.focus(),e.scrollIntoView({block:"nearest"}))}_focusResnap(){this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot?.querySelectorAll("pg-capture-result")?.[1]?.shadowRoot?.querySelector("#pg-resnap")?.focus()}_focusSaved(){this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot?.querySelectorAll("pg-capture-result")?.[1]?.shadowRoot?.querySelector("#pg-saved")?.focus()}async _captureAction(e){if(this._capturePending!==null)return;this._captureActionError=null,this._captureTargetGone=!1,(e==="start"||e==="stop")&&(this._capturePending=e),this.requestUpdate();let t;try{if(e==="start"){let r=v.capture.target;if(r===null)return;let a=r.kind==="new_device"?v.capture.newName:r.id;t=await ns(this.hass,r.kind,a)}else e==="stop"?t=await rs(this.hass,this._capture?.open?.capture_id):t=await is(this.hass,this._capture?.open?.capture_id)}catch(r){t={ok:!1,refused:{code:w(r),details:{}}}}finally{this._capturePending=null}this._applyCaptureResult(t)}_applyCaptureResult(e){if(e.ok){this._captureActionError=null,this._loadCapture();return}let t=e.refused.code,r=ft(t);this._captureActionError=r!==null?i(this._lang,r,e.refused.details):i(this._lang,"error.generic",{code:t}),this.requestUpdate()}_captureDialogEl(){return this._captureDialog==="capdel"?this.renderRoot.querySelector("pg-capture-delete-dialog"):this._captureDialog==="capre"?this.renderRoot.querySelector("pg-capture-reassign-dialog"):null}_openCaptureDialog(e){this._captureDialog=e,this._captureDialogPending=!1,this._captureDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>this._captureDialogEl()?.open())}_reassignToastName(e,t){return e===null?"":e.kind==="new_device"?t:(e.kind==="candidate"?this._capture?.targets.candidates:this._capture?.targets.devices)?.find(a=>a.id===e.id)?.name??""}async _onCaptureDialogSubmit(e){let t=e.detail,r=this._captureDialog,a=this._capture?.latest?.capture_id??null;if(r===null||a===null||this._captureDialogPending)return;this._captureDialogPending=!0,this._captureDialogError=null,this.requestUpdate();let l,c="";try{if(r==="capdel")l=await as(this.hass,a);else{let u=t.target??null,p=t.name??"";if(c=this._reassignToastName(u,p),u===null)l={ok:!1,refused:{code:"invalid_request",details:{}}};else{let f=u.kind==="new_device"?p:u.id;l=await os(this.hass,a,u.kind,f)}}}catch(u){l={ok:!1,refused:{code:w(u),details:{}}}}finally{this._captureDialogPending=!1}this._applyCaptureDialogResult(r,l,c)}_applyCaptureDialogResult(e,t,r){let a=this._captureDialogEl();if(t.ok){this._captureDialog=null,this._captureDialogError=null,this._captureActionError=null,this.requestUpdate(),this.updateComplete.then(()=>{a?.close();let c=e;this.renderRoot.querySelector("pg-toast")?.show(i(this._lang,xn(c),{name:r||i(this._lang,"candidate.unnamed")})),this._loadCapture(),this._focusAfterCapture(e)});return}let l=t.refused.code;if(l==="name_invalid"){this._captureDialogError=null,a?.showNameInvalid?.(),this.requestUpdate();return}if(l==="target_unknown"||l==="target_ambiguous"||l==="not_found"||l==="busy"){this._captureDialog=null,this._captureDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>{a?.close(),this._loadCapture()});return}this._captureDialogError=i(this._lang,"error.generic",{code:l}),this.requestUpdate()}_focusAfterCapture(e){let r=this.renderRoot.querySelector("pg-capture-tab")?.shadowRoot??null;if(e==="capdel"){let f=r?.querySelector("pg-live-capture")?.shadowRoot?.querySelector("h3");f&&(f.setAttribute("tabindex","-1"),f.focus());return}r?.querySelector("pg-capture-result")?.shadowRoot?.querySelectorAll("pg-button")?.[0]?.shadowRoot?.querySelector("button")?.focus()}_clearDeviceDetail(){this._devDetail=null,this._devDetailLoading=!1,this._devDetailError=null,this._devDetailRequestedFor=null,this._devProposalPending=null,this._devProposalError=null,this._devProposalConflict=!1,this._devMergeOpen=!1,this._devMergePending=!1,this._devMergeError=null,this._devMergeConflict=!1,this._devMergeUuid=null,this._devMergeExpectV=null,this._devMergeCandidates=[],this._undoPending=!1,this._undoError=null,this._undoStale=!1,this._undoBlocked=!1,this._undoUuid=null,this._undoExpectV=null,this._rbkOpen=!1,this._rbkTargetV=null,this._rbkUndoesMerge=!1,this._rbkPending=!1,this._rbkError=null,this._rbkStale=!1,this._rbkUuid=null,this._rbkExpectV=null,this._devRenamePending=!1,this._devRenameError=null,this._devRenameConflict=!1,this._devRenameUuid=null,this._devRenameExpect=null,this._occPendingStart=null,this._occPendingRestore=null,this._occConflict=!1,this._stopBackfillPoll(),this._bkfState=null,this._bkfPending=null,this._bkfDialogError=null,this._bkfRefusal=null,this._bkfStale=!1,this._bkfRemoveStale=!1,this._bkfExpect=null,this._bkfAck=!1,this._bkfWrittenAt=null,this._bkfUuid=null,this._pushedHistory=!1}_ensureDeviceDetail(){let e=this._devSelected;e===null||this._devDetailRequestedFor===e||(this._devDetailRequestedFor=e,this._loadDeviceDetail(e))}async _loadDeviceDetail(e){let t=++this._devDetailRequestSeq;this._devDetailLoading=!0,this._devDetailError=null,this.requestUpdate();try{let r=await Ui(this.hass,e);if(t!==this._devDetailRequestSeq)return;this._devSelected===e&&(this._devDetail=r,this._devConflict=!1,this._devProposalError=null,this._loadBackfillState(e))}catch(r){if(t!==this._devDetailRequestSeq)return;if(this._devSelected===e){let a=w(r);a==="conflict"?(this._clearDeviceDetail(),this._devSelected=null,this._devConflict=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusDeviceList())):this._devDetail!==null?this._actionError=a:this._devDetailError=a}}finally{t===this._devDetailRequestSeq&&(this._devDetailLoading=!1,this.requestUpdate())}}get _reloadRequired(){return this._info?Ti(this._info,{apiVersion:1,bundleHash:Td}):!1}_applyRoute(){let e=Jo(this._routeHandled,this.route);if(!e.apply)return;this._routeHandled=e.handled,this._wide||(this._pushedHistory=!1,this._comparing&&this._closeCompare(),this._leaveNarrowDetail()),this._onTab(new CustomEvent("pg-tab",{detail:e.target?.tab??"review"}));let t=e.target?.focus;t!==void 0&&this.updateComplete.then(()=>{this._trainingEl()?.focusSettingsTarget(t)})}async _submitProposal(e){let t=this._devDetail,r=t?.proposal??null;if(t===null||r===null||this._devProposalPending!==null)return;let a=t.device.uuid,l=r.source;this._devProposalPending=e,this._devProposalError=null,this._devProposalConflict=!1,this.requestUpdate();try{if(e==="accept"?await Oi(this.hass,a,r.proposed_at):await Ii(this.hass,a,r.proposed_at),this._devSelected!==a)return;this._devProposalPending=null,this._devProposalConflict=!1,this._showProposalToast(e,t.device.name,l),this._devDetailRequestedFor=null,await this._loadDevices(),this.updateComplete.then(()=>this._focusDeviceName())}catch(c){if(this._devSelected!==a)return;this._devProposalPending=null;let u=w(c);u==="conflict"?(this._devProposalConflict=!0,this._devProposalError=null,this.requestUpdate(),this.updateComplete.then(()=>this._focusProposalBanner())):(this._devProposalError=u,this.requestUpdate())}}_showProposalToast(e,t,r){let a=r==="merge",l=e==="accept"?a?"toast.mrg_accepted":"toast.prop_accepted":a?"toast.mrg_discarded":"toast.prop_discarded",c=t||i(this._lang,"candidate.unnamed"),u=i(this._lang,l,{name:c});this.renderRoot.querySelector("pg-toast")?.show(u)}_devMergeDialogEl(){return this.renderRoot.querySelector("pg-merge-dialog.merge-device")}_devMergeRows(){return this._devMergeCandidates}_showMergeStartedToast(e){let t=e[0]?.signature_id,a=this._devMergeCandidates.find(c=>c.signature_id===t)?.name||i(this._lang,"candidate.unnamed"),l=i(this._lang,"toast.mrg_started",{name:a});this.renderRoot.querySelector("pg-toast")?.show(l)}_focusMergeDeviceButton(){this._deviceDetailEl()?.focusMergeOpen()}_focusDevMergeBanner(){this.renderRoot.querySelector("pg-banner.dev-merge-stale")?.shadowRoot?.querySelector(".action")?.focus()}_mergeUndoDialogEl(){return this.renderRoot.querySelector("pg-merge-undo-dialog")}_focusMergeUndoBanner(){(this.renderRoot.querySelector("pg-banner.mrg-undo-stale")??this.renderRoot.querySelector("pg-banner.mrg-undo-blocked"))?.shadowRoot?.querySelector(".action")?.focus()}_rollbackDialogEl(){return this.renderRoot.querySelector("pg-rollback-dialog")}_focusRollbackBanner(){this.renderRoot.querySelector("pg-banner.dev-versions-stale")?.shadowRoot?.querySelector(".action")?.focus()}_focusVersionsHeading(){this._deviceDetailEl()?.focusVersionsHeading()}_deviceRenameDialogEl(){return this.renderRoot.querySelector("pg-rename-dialog.device-rename")}_focusRenameOpen(){this._deviceDetailEl()?.focusRenameOpen()}_focusRenameBanner(){this.renderRoot.querySelector("pg-banner.dev-rename-stale")?.shadowRoot?.querySelector(".action")?.focus()}async _loadBackfillState(e){let t=++this._bkfRequestSeq;try{let r=await us(this.hass,e);if(t!==this._bkfRequestSeq||this._devSelected!==e)return;this._bkfState=r,r.preview!==null&&this._bkfUuid===e&&this._bkfExpect===null&&(this._bkfExpect=r.preview.expect)}catch{if(t!==this._bkfRequestSeq||this._devSelected!==e)return}this._scheduleBackfillPoll(),this.requestUpdate()}_scheduleBackfillPoll(){this._stopBackfillPoll(),ca(this._bkfState?.job??null,this.hass.connected===!0,this._tab==="devices")&&(this._bkfPoll=window.setTimeout(()=>{this._bkfPoll=null;let e=this._devSelected;e!==null&&this._loadBackfillState(e).then(()=>{this._devSelected===e&&this._bkfState?.job?.state!=="running"&&(this._devDetailRequestedFor=null,this._ensureDeviceDetail())})},1e4))}_stopBackfillPoll(){this._bkfPoll!==null&&(window.clearTimeout(this._bkfPoll),this._bkfPoll=null)}_backfillDialogEl(){return this.renderRoot.querySelector("pg-backfill-dialog")}_openBackfillDialog(e,t){this._bkfUuid=e,this._bkfExpect=t,this._bkfAck=!1,this._bkfDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>this._backfillDialogEl()?.open())}_focusBackfillRefusalBanner(){this.renderRoot.querySelector("pg-banner.bkf-refused")?.focus()}_focusBackfillStaleBanner(){(this.renderRoot.querySelector("pg-banner.bkf-stale")??this.renderRoot.querySelector("pg-banner.bkf-remove-stale"))?.shadowRoot?.querySelector(".action")?.focus()}_backfillRemoveDialogEl(){return this.renderRoot.querySelector("pg-backfill-remove-dialog")}_shareTabEl(){return this.renderRoot.querySelector("pg-share-tab")}_shareFail(e){this._actionError=e,this._shareOwnsActionError=!0,this.requestUpdate()}_shareClearFailures(){this._shareRefusal=null,this._shareConflict=!1,this._shareOwnsActionError&&(this._actionError=null,this._shareOwnsActionError=!1)}_shareRaiseRefusal(e,t,r){this._tab==="share"&&(this._shareRefusal={key:e,code:t,limitBytes:r??null},this.requestUpdate(),this.updateComplete.then(()=>{this.renderRoot.querySelector("pg-banner.share-refused")?.focus()}))}_shareRaiseConflict(){this._tab==="share"&&(this._shareConflict=!0,this.requestUpdate(),this.updateComplete.then(()=>{this.renderRoot.querySelector("pg-banner.share-conflict")?.shadowRoot?.querySelector(".action")?.focus()}))}async _loadShareState(e={}){let t=e.busy!==!1,r=e.quiet===!0,a=++this._shareRequestSeq;t&&(this._shareBusySeq=a,this._shareBusy=!0,this._shareState===null&&(this._shareLoad="loading"),this.requestUpdate());let l=!1;try{let c=await fs(this.hass);if(a!==this._shareRequestSeq)return!1;c.ok?(this._shareState=c.state,this._shareLoad="ready",l=!0,this._shareSettle(c.state),this._uploadSettle(c.state),this.requestUpdate()):(c.refused.code==="unauthorized"||!r)&&this._shareReadFailed(c.refused.code)}catch(c){if(a!==this._shareRequestSeq)return!1;let u=w(c);(u==="unauthorized"||!r)&&this._shareReadFailed(u)}finally{a===this._shareBusySeq&&(this._shareBusy=!1,this.requestUpdate())}return this._scheduleSharePoll(),l}_shareReadFailed(e){if(e==="unauthorized"){this._shareLoad="forbidden";return}if(this._shareState===null){this._shareLoad=e==="not_loaded"?"not_loaded":"error";return}this._shareFail(e)}_shareSettle(e){let t=this._lang;if(e.job?.state==="running"){this._shareStatus="building",this._shareAttempt===null?this._shareAttempt={sawRunning:!0}:this._shareAttempt.sawRunning=!0;return}if(this._tab==="share"){if(this._shareStatus==="building"){let r=this._shareAttempt;if(e.job?.state==="failed"){this._shareStatus=null,this._shareAttempt=null,this._shareRaiseRefusal(_n(e.job.code),e.job.code,e.limit_bytes);return}if(r!==null&&!r.sawRunning)return;this._shareAttempt=null,r!==null&&e.build!==null&&e.stale===null?(this._shareStatus="done",this._showToastText(i(t,"toast.share_built",{size:F(t,e.build.total_bytes)}))):this._shareStatus=null;return}this._shareStatus==="done"&&(e.stale!==null||e.build===null)&&(this._shareStatus=null)}}_uploadSettle(e){let t=this._uploadAttempt;if(t===null)return;let r=e.upload,a=Js(t,r);if(a==="wait"||(this._uploadAttempt=null,a==="dropped"||this._tab!=="share"))return;let l=r.status;if(l===null)return;let c=Xs(l,r.endpoint_host,this._lang);c!==null&&(c.kind==="toast"?this._showToastText(i(this._lang,c.key,c.params)):this._uploadRaiseBanner(c.key,c.params,!1))}_scheduleSharePoll(){this._stopSharePoll(),!(!this.hass||!Fs(this._shareState,this.hass.connected===!0,this._tab==="share"))&&(this._sharePoll=window.setTimeout(()=>{this._sharePoll=null,this._loadShareState({busy:!1,quiet:!0})},Is))}_stopSharePoll(){this._sharePoll!==null&&(window.clearTimeout(this._sharePoll),this._sharePoll=null)}_leaveShareTab(){this._stopSharePoll(),this._shareRefusal=null,this._shareConflict=!1,this._uploadBanner=null,this._uploadAttempt=null,this._shareOwnsActionError&&(this._actionError=null,this._shareOwnsActionError=!1)}async _focusShareBuild(){await this.updateComplete;let e=this._shareTabEl();await e?.updateComplete,e?.focusBuild()}async _focusUploadHeading(){await this.updateComplete;let e=this._shareTabEl();await e?.updateComplete,await e?.focusUploadHeading()}_uploadRaiseBanner(e,t,r){this._tab==="share"&&(this._uploadBanner={key:e,params:t,reload:r},this.requestUpdate(),this.updateComplete.then(()=>{this.renderRoot.querySelector("pg-banner.upload-banner")?.focus()}))}async _focusShareCategory(e,t){await this.updateComplete;let r=this._shareTabEl();await r?.updateComplete,r?.focusCategorySelect(e,t)}saveShareBlob(e,t){let r=URL.createObjectURL(e),a=document.createElement("a");a.href=r,a.download=t,document.body.appendChild(a),a.click(),a.remove(),window.setTimeout(()=>URL.revokeObjectURL(r),3e4)}_reviewMergeDialogEl(){return this.renderRoot.querySelector("pg-merge-device-dialog")}_showMergeStartedDeviceToast(e,t,r){let a=i(this._lang,"toast.mrg_started_device",{name:e,device:t}),l={label:i(this._lang,"mrg.open_device"),onAction:()=>this._openDeviceFromToast(r)};this._showActionToast(a,l)}_focusReviewMergeBanner(){this.renderRoot.querySelector("pg-banner.review-merge-stale")?.shadowRoot?.querySelector(".action")?.focus()}_occurrenceTarget(){if(this._tab==="devices"){let t=this._devDetail?.device.uuid;return t?{kind:"device",id:t}:null}let e=this._detail?.candidate.signature_id;return e?{kind:"candidate",id:e}:null}_sameOccurrenceTarget(e){let t=this._occurrenceTarget();return e===null?t===null:t===null||t.kind!==e.kind||t.id!==e.id?!1:(e.kind==="device"?this._devSelected:this._selected)===e.id}_settleOccurrenceTransients(){this._occPendingStart=null,this._occPendingRestore=null,this._occConflict=!1}_settleProposalTransients(){this._devProposalPending=null,this._devProposalError=null,this._devProposalConflict=!1}_occurrenceRows(){let e=this._tab==="devices"?this._devDetail?.evidence:this._detail?.evidence;return e&&e.state==="ready"&&e.data?e.data.occurrences??[]:[]}_occurrenceKeys(){return this._occurrenceRows().map(e=>e.start_ms).filter(e=>typeof e=="number").map(e=>String(e))}_dismissedIds(){let e=this._tab==="devices"?this._devDetail?.evidence:this._detail?.evidence;return e&&e.state==="ready"&&e.data?(e.data.dismissed??[]).map(t=>t.id):[]}_whenText(e){return x(e,this.hass.config.time_zone,this._lang)??i(this._lang,"common.na")}async _dismissOccurrence(e,t){let r=this._occurrenceTarget();if(r===null||this._occPendingStart!==null)return;let a=this._occurrenceKeys();this._occPendingStart=e.start_ms,this._occConflict=!1,this._actionError=null,this.requestUpdate();let l;try{l=await un(this.hass,r,e.start_ms,t)}catch(c){if(!this._sameOccurrenceTarget(r))return;this._occPendingStart=null;let u=w(c);if(u==="plug_confirm_required"){this._openOccurrenceConfirm(e);return}this._onOccurrenceFailure(u);return}this._sameOccurrenceTarget(r)&&(this._showDismissToast(l,e),this._occPendingStart=null,await this._rereadOpenDetail(),this._tab!=="devices"&&this._detailError!==null&&await this._loadList(!0),await this.updateComplete,this._focusOccurrenceAfterRemoval(e.origin,a,String(e.start_ms)))}_focusOccurrenceAfterRemoval(e,t,r){let a=Ha(t,r);e==="tile"?this._focusAfterTileRemoval(a):this._focusAfterRemoval(a)}_showDismissToast(e,t){let r=i(this._lang,Ka(e.below_min),{when:this._whenText(t.when_ms)}),a=e.id;this._showActionToast(r,{label:i(this._lang,"occ.undo"),onAction:()=>{this._restoreOccurrence(a)}})}_openOccurrenceConfirm(e){let t=this._occurrenceTarget();t!==null&&(this._occDialogDetail=e,this._occDialogTarget=t,this._occDialogPending=!1,this._occDialogError=null,this.requestUpdate(),this.updateComplete.then(()=>this._occDialogEl()?.open()))}_occDialogEl(){return this.renderRoot.querySelector("pg-occurrence-dismiss-dialog")}async _submitOccurrenceConfirm(){let e=this._occDialogDetail,t=this._occDialogTarget;if(e===null||t===null||this._occDialogPending)return;let r=this._occurrenceKeys();this._occDialogPending=!0,this._occDialogError=null,this.requestUpdate();let a;try{a=await un(this.hass,t,e.start_ms,!0)}catch(l){if(!this._sameOccurrenceTarget(t))return;this._occDialogPending=!1;let c=w(l);if(c==="conflict"){this._occDialogDetail=null,this._occDialogTarget=null,this.requestUpdate(),this.updateComplete.then(()=>{this._occDialogEl()?.close(),this._onOccurrenceFailure(c)});return}this._occDialogError=i(this._lang,"error.generic",{code:c}),this.requestUpdate();return}this._sameOccurrenceTarget(t)&&(this._occDialogPending=!1,this._occDialogDetail=null,this._occDialogTarget=null,this.requestUpdate(),await this.updateComplete,this._occDialogEl()?.close(),this._showDismissToast(a,e),await this._rereadOpenDetail(),this._tab!=="devices"&&this._detailError!==null&&await this._loadList(!0),await this.updateComplete,this._focusOccurrenceAfterRemoval(e.origin,r,String(e.start_ms)))}_onOccurrenceFailure(e){if(e==="conflict"){this._occConflict=!0,this.requestUpdate(),this.updateComplete.then(()=>this._focusOccurrenceBanner());return}this._actionError=e,this.requestUpdate()}async _restoreOccurrence(e){if(this._occPendingRestore!==null)return;let t=this._occurrenceTarget();this._occPendingRestore=e,this._occConflict=!1,this._actionError=null,this.requestUpdate();try{await pn(this.hass,e)}catch(r){if(!this._sameOccurrenceTarget(t))return;this._occPendingRestore=null,this._onOccurrenceFailure(w(r));return}this._sameOccurrenceTarget(t)&&(this._occPendingRestore=null,this._occurrenceTarget()===null&&this._tab!=="devices"?await this._loadList(!0):await this._rereadOpenDetail(),await this.updateComplete,this._focusRunsHeading(),this._showToastText(i(this._lang,"toast.occ_restored")))}async _restoreFromList(e){if(this._occPendingRestore!==null)return;let t=this._occurrenceTarget(),r=this._dismissedIds();this._occPendingRestore=e,this._occConflict=!1,this._actionError=null,this.requestUpdate();try{await pn(this.hass,e)}catch(l){if(!this._sameOccurrenceTarget(t))return;this._occPendingRestore=null,this._onOccurrenceFailure(w(l));return}if(!this._sameOccurrenceTarget(t))return;this._occPendingRestore=null,await this._rereadOpenDetail(),this._tab!=="devices"&&this._detailError!==null&&await this._loadList(!0),await this.updateComplete;let a=r.filter(l=>l!==e);this._focusAfterRestore(Ua(r,e,a.length>0)),this._showToastText(i(this._lang,"toast.occ_restored"))}async _rereadOpenDetail(){if(this._tab==="devices"){let t=this._devSelected;t!==null&&(this._devDetailRequestedFor=t,await this._loadDeviceDetail(t));return}let e=this._selected;e!==null&&(this._detailRequestedFor=e,await this._loadDetail(e))}_occurrenceDetailEl(){return this._tab==="devices"?this._deviceDetailEl():this._detailEl()}_focusAfterRemoval(e){let t=this._occurrenceDetailEl();e.kind==="item"?t?.focusRun(Number(e.key)):t?.focusHeading()}_focusAfterTileRemoval(e){let t=this._occurrenceDetailEl();e.kind==="item"?t?.focusTile(Number(e.key)):t?.focusTracesHeading()}_focusAfterRestore(e){let t=this._occurrenceDetailEl();e.kind==="item"?t?.focusRestore(e.key):e.kind==="disclosure"?t?.focusDisclosure():t?.focusHeading()}_focusRunsHeading(){this._occurrenceDetailEl()?.focusHeading()}_focusOccurrenceBanner(){this.renderRoot.querySelector("pg-banner.occ-stale")?.shadowRoot?.querySelector(".action")?.focus()}_showActionToast(e,t){this.renderRoot.querySelector("pg-toast")?.show(e,t,ai)}_showToastText(e){this.renderRoot.querySelector("pg-toast")?.show(e)}_deviceDetailEl(){return this.renderRoot.querySelector("pg-devices-tab")?.shadowRoot?.querySelector("pg-device-detail")??null}_focusDeviceName(){this._deviceDetailEl()?.focusName()}_focusProposalBanner(){this.renderRoot.querySelector("pg-banner.prop-stale")?.shadowRoot?.querySelector(".action")?.focus()}_pushDetailHistory(){try{history.pushState(Dd,"",location.href),this._pushedHistory=!0}catch{this._pushedHistory=!1}}_leaveNarrowDetail(){if(this._pushedHistory){history.back();return}this._clearDetail(),this._selected=null,this._clearDeviceDetail(),this._devSelected=null,this.requestUpdate()}_dialogEl(){return this._devMergeOpen?this.renderRoot.querySelector("pg-merge-dialog.merge-device"):this._dialog==="rename"?this.renderRoot.querySelector("pg-rename-dialog:not(.device-rename)"):this._dialog==="confirm"?this.renderRoot.querySelector("pg-confirm-dialog"):this._dialog==="merge"?this.renderRoot.querySelector("pg-merge-dialog:not(.merge-device)"):this._dialog==="dismiss"?this.renderRoot.querySelector("pg-dismiss-dialog"):null}_detailName(e){return this._detail?.candidate.name??i(e,"candidate.unnamed")}_showToast(e,t){let r=t||i(this._lang,"candidate.unnamed"),a=i(this._lang,xn(e),{name:r});this.renderRoot.querySelector("pg-toast")?.show(a)}_listEl(){return this.renderRoot.querySelector("pg-candidate-list")}_deviceListEl(){return this.renderRoot.querySelector("pg-devices-tab")?.shadowRoot?.querySelector("pg-device-list")??null}_focusDeviceList(){let t=this.renderRoot.querySelector("pg-banner.conflict")?.shadowRoot?.querySelector(".action");if(t){t.focus();return}if(this._devSelected!==null){this._deviceListEl()?.focusRow(this._devSelected);return}this._deviceListEl()?.focusHeading()}_detailEl(){return this.renderRoot.querySelector("pg-candidate-detail")}async _afterActionApply(e){let t=(this._rows??[]).map(c=>c.signature_id),{select:r,backToList:a,focus:l}=Va(e,{previousIds:this._actionPreviousIds,removedId:this._actionRemovedId,currentIds:t,wide:this._wide});if(a){let c=this._pushedHistory;this._selected=null,this._clearDetail(),this.requestUpdate(),c&&history.back()}else this._selected=r,r===null?this._clearDetail():this._ensureDetail(),this.requestUpdate();await this.updateComplete,this._focusAfter(l,r)}_focusAfter(e,t){if(e==="rename"){this._detailEl()?.focusAction("rename");return}if(e==="heading"){this._listEl()?.focusHeading();return}t!==null&&this._listEl()?.focusRow(t)}_mergeRows(){let e=this._detail?.candidate.signature_id;return(this._rows??[]).filter(t=>t.signature_id!==e)}_applyActionOutcome(e,t,r){let a=Ra(e);if(a.close){let l=this._dialogEl();if(this._dialog=null,this._dialogTarget=null,this._dialogError=null,"refetch"in a){this.requestUpdate(),this.updateComplete.then(async()=>{l?.close(),this._showToast(t,r),await this._loadList(!0)==="ok"&&await this._afterActionApply(t)});return}this._detailError="conflict",this.requestUpdate(),this.updateComplete.then(()=>l?.close());return}if("field"in a){this._dialogError=null,this._dialogEl()?.showNameInvalid?.(),this.requestUpdate();return}if("showGate"in a){this.renderRoot.querySelector("pg-confirm-dialog")?.showGate?.(),this.requestUpdate();return}this._dialogError=a.alert==="error.generic"?i(this._lang,a.alert,{code:a.code}):i(this._lang,a.alert),this.requestUpdate()}_renderLoading(e){return o`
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
              ${L(e,"orphans",this._orphanCount)}
            </p>`:d}
      </section>
    `}_renderListPane(e,t){return o`
      <div class="list-pane" aria-busy=${t.busy?"true":d}>
        ${t.busy?o`<span class="visually-hidden">${i(e,"common.loading")}</span>`:d}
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
    `}_renderDetailError(e){let t=Ea(this._detailError??"unknown"),r="error"in t?i(e,t.error.key,{code:t.error.code}):i(e,"banner.conflict");return o`
      <div class="detail-error">
        <p class="pg-body">${r}</p>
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
        .disabled=${Ye({connected:this.hass.connected===!0,pending:this._dialogPending})}
        .pendingStart=${this._occPendingStart}
        .pendingRestoreId=${this._occPendingRestore}
        .offline=${this.hass.connected!==!0}
        @pg-check=${this._onRetryDetail}
        @pg-action=${this._onAction}
        @pg-occurrence-dismiss=${this._onOccurrenceDismiss}
        @pg-occurrence-restore=${this._onOccurrenceRestore}
      ></pg-candidate-detail>`:this._detailError!==null?this._renderDetailError(e):this._renderDetailLoading(e)}_renderCompare(e){let t=this._compareView();return t===null?d:o`<pg-compare
      .lang=${e}
      .tz=${this.hass.config.time_zone}
      .a=${t.a}
      .b=${t.b}
      .diff=${t.diff}
      .stepComparable=${t.stepComparable}
      .loading=${t.loading}
      .error=${t.error}
      .disabled=${Ye({connected:this.hass.connected===!0,pending:!1})}
      @pg-change=${this._onCompareChange}
      @pg-close=${this._onCloseCompare}
      @pg-reread=${this._onCompareReread}
    ></pg-compare>`}_renderPopulated(e,t){let r=this._comparing;return this._wide?o`
        ${this._renderListPane(e,t)}
        <section class="detail-pane">
          ${r?this._renderCompare(e):this._selected!==null?this._renderDetail(e):o`<p class="pg-body">${i(e,"detail.empty")}</p>`}
        </section>
      `:r?o`<section class="detail-pane">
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
    ></pg-banner>`}_renderVersionsStale(e){return o`<pg-banner
      class="dev-versions-stale"
      variant="danger"
      .text=${i(e,"dev.versions.stale")}
      .actionLabel=${i(e,"banner.prop_stale_action")}
      @pg-action=${this._onRollbackReload}
    ></pg-banner>`}_renderRenameStale(e){return o`<pg-banner
      class="dev-rename-stale"
      variant="danger"
      .text=${i(e,"dev.rename.stale")}
      .actionLabel=${i(e,"banner.prop_stale_action")}
      @pg-action=${this._onDeviceRenameReload}
    ></pg-banner>`}_renderBanners(e){let t=this._tab==="training",r=Ma({reloadRequired:this._reloadRequired,offline:this.hass.connected!==!0,conflict:this._detailError==="conflict"||this._devConflict||this._captureConflict,actionError:this._actionError!==null}).filter(D=>!t||D==="reload_required"||D==="offline"),a=!t&&this._devProposalConflict,l=!t&&this._occConflict,c=!t&&this._devMergeConflict,u=!t&&this._reviewMergeConflict,p=!t&&this._undoStale,f=!t&&this._undoBlocked,_=!t&&this._rbkStale,y=!t&&this._devRenameConflict,k=this._tab==="devices"&&this._bkfRefusal!==null,R=this._tab==="devices"&&this._bkfStale,T=this._tab==="devices"&&this._bkfRemoveStale,B=this._tab==="share"&&this._shareRefusal!==null,C=this._tab==="share"&&this._shareConflict,b=this._tab==="share"&&this._uploadBanner!==null;return r.length===0&&!a&&!l&&!c&&!u&&!p&&!f&&!_&&!y&&!k&&!R&&!T&&!B&&!C&&!b?d:o`<div class="banners">
      ${r.map(D=>this._renderBanner(D,e))}
      ${a?this._renderPropStale(e):d}
      ${l?this._renderOccStale(e):d}
      ${c?this._renderDevMergeStale(e):d}
      ${u?this._renderReviewMergeStale(e):d}
      ${p?this._renderMergeUndoStale(e):d}
      ${f?this._renderMergeUndoBlocked(e):d}
      ${_?this._renderVersionsStale(e):d}
      ${y?this._renderRenameStale(e):d}
      ${k?this._renderBkfRefused(e):d}
      ${R?this._renderBkfStale(e):d}
      ${T?this._renderBkfRemoveStale(e):d}
      ${B?this._renderShareRefused(e):d}
      ${C?this._renderShareConflict(e):d}
      ${b?this._renderUploadBanner(e):d}
    </div>`}_renderUploadBanner(e){let t=this._uploadBanner;return t===null?d:o`<pg-banner
      class="upload-banner"
      tabindex="-1"
      variant="danger"
      .text=${i(e,t.key,t.params)}
      .actionLabel=${t.reload?i(e,"banner.reload_action"):""}
      @pg-action=${this._onReload}
    ></pg-banner>`}_renderShareRefused(e){let t=this._shareRefusal;return t===null?d:o`<pg-banner
      class="share-refused"
      tabindex="-1"
      variant="danger"
      .text=${i(e,t.key,{limit:F(e,t.limitBytes),code:t.code??"unknown"})}
    ></pg-banner>`}_renderShareConflict(e){return o`<pg-banner
      class="share-conflict"
      variant="danger"
      .text=${i(e,"banner.share_conflict")}
      .actionLabel=${i(e,"banner.share_reload")}
      @pg-action=${this._onShareReload}
    ></pg-banner>`}_renderBkfRefused(e){return o`<pg-banner
      class="bkf-refused"
      tabindex="-1"
      variant="danger"
      .text=${i(e,_t(this._bkfRefusal))}
    ></pg-banner>`}_renderBkfStale(e){return o`<pg-banner
      class="bkf-stale"
      variant="danger"
      .text=${i(e,"banner.bkf_stale")}
      .actionLabel=${i(e,"banner.bkf_reload")}
      @pg-action=${this._onBackfillReload}
    ></pg-banner>`}_renderBkfRemoveStale(e){return o`<pg-banner
      class="bkf-remove-stale"
      variant="danger"
      .text=${i(e,"banner.bkf_remove_stale")}
      .actionLabel=${i(e,"banner.bkf_reload")}
      @pg-action=${this._onBackfillReload}
    ></pg-banner>`}_renderState(e,t){switch(t.kind){case"loading":return this._renderLoading(e);case"error":return this._renderError(e);case"not_loaded":return this._renderNotLoaded(e);case"forbidden":return this._renderForbidden(e);case"empty":return this._renderEmpty(e);default:return this._renderPopulated(e,t)}}_renderTabPanel(e,t,r){return this._tab==="review"?o`<div
        class="content ${r?"two-pane":""}"
        role="tabpanel"
        id="panel-review"
        aria-labelledby="tab-review"
      >
        ${this._renderState(e,t)}
      </div>`:this._tab==="capture"?this._renderCapturePanel(e):this._tab==="share"?this._renderSharePanel(e):this._tab==="training"?this._renderTrainingPanel(e):this._renderDevicesPanel(e)}_renderCapturePanel(e){return o`<div
      class="content"
      role="tabpanel"
      id="panel-capture"
      aria-labelledby="tab-capture"
      aria-busy=${this._captureLoading?"true":d}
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
        .target=${v.capture.target}
        .name=${v.capture.newName}
        .targetGone=${this._captureTargetGone}
        .pending=${this._capturePending}
        .canStart=${this._captureCanStart()}
        .errorText=${this._captureActionError}
        .disabled=${Ye({connected:this.hass.connected===!0,pending:this._capturePending!==null})}
        .rangeS=${v.residual.rangeS}
        .residual=${v.residual.answer}
        .residualLoading=${this._residualLoading}
        .residualError=${this._residualError}
        .draft=${v.draft}
        .preview=${v.capture.preview}
        .previewLoading=${v.capture.previewLoading}
        .previewError=${v.capture.previewError}
        .previewErrorCode=${this._previewErrCode}
        .previewReason=${this._previewReasonText()}
        .stale=${this._previewStale()}
        .creating=${v.capture.creating}
        .createError=${v.capture.createError}
        .saved=${v.capture.saved}
        .resnap=${v.capture.resnap}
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
    </div>`}_renderSharePanel(e){return o`<div
      class="content"
      role="tabpanel"
      id="panel-share"
      aria-labelledby="tab-share"
    >
      <pg-share-tab
        .lang=${e}
        .offline=${this.hass.connected!==!0}
        .loadState=${this._shareLoad}
        .state=${this._shareState}
        .tz=${this.hass.config.time_zone}
        .busy=${this._shareBusy}
        .consentPending=${this._shareConsentPending}
        .categoryPending=${this._shareCategoryPending}
        .downloadPending=${this._shareDownloadPending}
        .uploadPending=${this._uploadConsentPending}
        .uploadRevokePending=${this._uploadRevokePending}
        .uploadNowPending=${this._uploadNowPending}
        .uploadSchedulePending=${this._uploadSchedulePending}
        .statusLine=${this._shareStatus}
        @pg-share-retry=${this._onShareRetry}
        @pg-share-consent=${this._onShareConsent}
        @pg-share-upload-consent=${this._onUploadConsent}
        @pg-share-upload-revoke=${this._onUploadRevoke}
        @pg-share-upload-now=${this._onUploadNow}
        @pg-share-upload-schedule=${this._onUploadSchedule}
        @pg-share-category=${this._onShareCategory}
        @pg-share-build=${this._onShareBuild}
        @pg-share-download=${this._onShareDownload}
        @pg-share-copied=${this._onShareCopied}
      ></pg-share-tab>
    </div>`}_renderTrainingPanel(e){return o`<div
      class="content"
      role="tabpanel"
      id="panel-training"
      aria-labelledby="tab-training"
    >
      <pg-training-tab
        .hass=${this.hass}
        .lang=${e}
        .tz=${this.hass.config.time_zone}
        .offline=${this.hass.connected!==!0}
        @pg-training-toast=${this._onTrainingToast}
        @pg-training-navigate=${this._onTrainingNavigate}
        @pg-settings-toast=${this._onSettingsToast}
      ></pg-training-tab>
    </div>`}_trainingEl(){return this.renderRoot.querySelector("pg-training-tab")}_openDevicesReport(){this._onTab(new CustomEvent("pg-tab",{detail:"devices"})),this._loadReport(),this._loadDevices(),this.updateComplete.then(()=>{this._devicesTabEl()?.focusReportHeading()})}_devicesTabEl(){return this.renderRoot.querySelector("pg-devices-tab")}_renderDevicesPanel(e){return o`<div
      class="content"
      role="tabpanel"
      id="panel-devices"
      aria-labelledby="tab-devices"
    >
      <pg-devices-tab
        .lang=${e}
        .hass=${this.hass}
        .tz=${this.hass.config.time_zone}
        .wide=${this._wide}
        .rows=${v.devices.rows}
        .loading=${v.devices.loading}
        .error=${v.devices.error}
        .selected=${this._devSelected}
        .detail=${this._devDetail}
        .detailLoading=${this._devDetailLoading}
        .detailError=${this._devDetailError}
        .report=${this._report}
        .reportLoading=${this._reportLoading}
        .reportError=${this._reportError}
        .compare=${this._compareView()}
        .checking=${this._devDetailLoading}
        .disabled=${Ye({connected:this.hass.connected===!0,pending:this._dialogPending})}
        .proposalPending=${this._devProposalPending}
        .proposalError=${this._devProposalError}
        .offline=${this.hass.connected!==!0}
        .mergeUndo=${this._devDetail?.merge_undo??null}
        .backfillState=${this._bkfState}
        .backfillPending=${this._bkfPending}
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
        @pg-rollback-open=${this._onRollbackOpen}
        @pg-device-rename-open=${this._onDeviceRenameOpen}
        @pg-backfill-open=${this._onBackfillOpen}
        @pg-backfill-cancel=${this._onBackfillCancel}
        @pg-backfill-review=${this._onBackfillReview}
        @pg-backfill-rerun=${this._onBackfillRerun}
        @pg-backfill-retry=${this._onBackfillRetry}
        @pg-backfill-remove-open=${this._onBackfillRemoveOpen}
        @pg-change=${this._onCompareChange}
        @pg-close=${this._onCloseCompare}
        @pg-reread=${this._onCompareReread}
        @pg-settings-toast=${this._onSettingsToast}
      ></pg-devices-tab>
    </div>`}render(){if(!this.hass)return d;let e=this._lang,t=yt({rows:this._rows,loading:this._loading,error:this._error}),r=t.kind==="populated"&&this._wide,a=!this._wide&&(this._comparing||this._selected!==null||this._devSelected!==null),l=this._compareA?.name??i(e,"candidate.unnamed"),c=typeof document<"u"&&getComputedStyle(document.documentElement).direction==="rtl";return o`
      <pg-toolbar
        .hass=${this.hass}
        .narrow=${this.narrow}
        .showBack=${a}
        .refreshLabel=${this._tab==="review"&&!this._comparing?i(e,"nav.refresh"):i(e,"nav.refresh_tab")}
        .backLabel=${this._comparing?i(e,"nav.back_compare",{name:l}):this._tab==="review"?i(e,"nav.back"):i(e,"nav.back_devices")}
        @pg-refresh=${this._onRefresh}
        @pg-back=${this._onBack}
      ></pg-toolbar>
      <pg-tabs
        .lang=${e}
        .ids=${["review","capture","devices","share","training"]}
        .active=${this._tab}
        .rtl=${c}
        @pg-tab=${this._onTab}
      ></pg-tabs>
      <main class="body">
        ${this._renderBanners(e)}
        ${this._renderTabPanel(e,t,r)}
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
      <pg-rename-dialog
        class="device-rename"
        .lang=${e}
        .dialogKind=${"rename"}
        .heading=${i(e,"dev.rename.title")}
        .initialName=${this._devDetail?.device.name??""}
        .pending=${this._devRenamePending}
        .errorText=${this._devRenameError}
        @pg-submit=${this._onDeviceRenameSubmit}
        @pg-cancel=${this._onDeviceRenameCancel}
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
        .preselect=${this._reviewMergePreselect}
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
      <pg-rollback-dialog
        .lang=${e}
        .dialogKind=${"rbk"}
        .heading=${i(e,"dev.rollback.title",{v:this._rbkTargetV??0})}
        .targetV=${this._rbkTargetV}
        .undoesMerge=${this._rbkUndoesMerge}
        .pending=${this._rbkPending}
        .errorText=${this._rbkError}
        @pg-submit=${this._onRollbackSubmit}
        @pg-cancel=${this._onRollbackCancel}
      ></pg-rollback-dialog>
      <pg-backfill-dialog
        .lang=${e}
        .tz=${this.hass.config.time_zone}
        .dialogKind=${"bkf"}
        .heading=${i(e,"bkf.dlg.title",{name:this._devDetail?.device.name??i(e,"candidate.unnamed")})}
        .state=${this._bkfState}
        .device=${this._devDetail?.device??null}
        .pending=${this._bkfPending!==null}
        .errorText=${this._bkfDialogError}
        @pg-submit=${this._onBackfillSubmit}
        @pg-cancel=${this._onBackfillDialogCancel}
      ></pg-backfill-dialog>
      <pg-backfill-remove-dialog
        .lang=${e}
        .tz=${this.hass.config.time_zone}
        .dialogKind=${"bkfrm"}
        .heading=${i(e,"bkf.rm.title",{name:this._devDetail?.device.name??i(e,"candidate.unnamed")})}
        .record=${this._bkfState?.record??this._devDetail?.backfill?.record??null}
        .pending=${this._bkfPending==="remove"}
        .errorText=${this._bkfDialogError}
        @pg-submit=${this._onBackfillRemoveSubmit}
        @pg-cancel=${this._onBackfillRemoveDialogCancel}
      ></pg-backfill-remove-dialog>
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
        .preselect=${this._comparePreselect}
        .pending=${!1}
        .errorText=${v.devices.error?i(e,"error.generic",{code:v.devices.error}):null}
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
        .initialTarget=${v.capture.target}
        .initialName=${v.capture.newName}
        .pending=${this._captureDialogPending}
        .errorText=${this._captureDialogError}
        @pg-submit=${this._onCaptureDialogSubmit}
        @pg-cancel=${this._onCaptureDialogCancel}
      ></pg-capture-reassign-dialog>
    `}};customElements.get("powerguesser-panel")||customElements.define("powerguesser-panel",li);export{li as PowerguesserPanel};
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
