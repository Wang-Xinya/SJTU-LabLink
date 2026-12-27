# SJTU-LabLink ZAP Security Scan Report

ZAP by [Checkmarx](https://checkmarx.com/).


## Summary of Alerts

| Risk Level | Number of Alerts |
| --- | --- |
| High | 0 |
| Medium | 0 |
| Low | 0 |
| Informational | 4 |




## Insights

| Level | Reason | Site | Description | Statistic |
| --- | --- | --- | --- | --- |
| Low | Warning |  | ZAP errors logged - see the zap.log file for details | 3    |
| Low | Warning |  | ZAP warnings logged - see the zap.log file for details | 31    |
| Info | Informational | http://127.0.0.1:8000 | Percentage of responses with status code 2xx | 83 % |
| Info | Informational | http://127.0.0.1:8000 | Percentage of responses with status code 3xx | 2 % |
| Info | Exceeded Low | http://127.0.0.1:8000 | Percentage of responses with status code 4xx | 13 % |
| Info | Informational | http://127.0.0.1:8000 | Percentage of endpoints with content type text/html | 100 % |
| Info | Informational | http://127.0.0.1:8000 | Percentage of endpoints with method GET | 80 % |
| Info | Informational | http://127.0.0.1:8000 | Percentage of endpoints with method POST | 20 % |
| Info | Informational | http://127.0.0.1:8000 | Count of total endpoints | 15    |







## Alerts

| Name | Risk Level | Number of Instances |
| --- | --- | --- |
| Authentication Request Identified | Informational | 1 |
| Session Management Response Identified | Informational | 6 |
| User Agent Fuzzer | Informational | Systemic |
| User Controllable HTML Element Attribute (Potential XSS) | Informational | 18 |




## Alert Detail



### [ Authentication Request Identified ](https://www.zaproxy.org/docs/alerts/10111/)



##### Informational (High)

### Description

The given request has been identified as an authentication request. The 'Other Info' field contains a set of key=value lines which identify any relevant fields. If the request is in a context which has an Authentication Method set to "Auto-Detect" then this rule will change the authentication to match the request identified.

* URL: http://127.0.0.1:8000/accounts/login/
  * Node Name: `http://127.0.0.1:8000/accounts/login/ ()(csrfmiddlewaretoken,password,username)`
  * Method: `POST`
  * Parameter: `username`
  * Attack: ``
  * Evidence: `password`
  * Other Info: `userParam=username
userValue=ZAP
passwordParam=password
referer=http://127.0.0.1:8000/accounts/login/
csrfToken=csrfmiddlewaretoken`


Instances: 1

### Solution

This is an informational alert rather than a vulnerability and so there is nothing to fix.

### Reference


* [ https://www.zaproxy.org/docs/desktop/addons/authentication-helper/auth-req-id/ ](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/auth-req-id/)



#### Source ID: 3

### [ Session Management Response Identified ](https://www.zaproxy.org/docs/alerts/10112/)



##### Informational (Medium)

### Description

The given response has been identified as containing a session management token. The 'Other Info' field contains a set of header tokens that can be used in the Header Based Session Management Method. If the request is in a context which has a Session Management Method set to "Auto-Detect" then this rule will change the session management to use the tokens identified.

* URL: http://127.0.0.1:8000/accounts/login/
  * Node Name: `http://127.0.0.1:8000/accounts/login/`
  * Method: `GET`
  * Parameter: `csrftoken`
  * Attack: ``
  * Evidence: `csrftoken`
  * Other Info: `cookie:csrftoken`
* URL: http://127.0.0.1:8000/accounts/register/
  * Node Name: `http://127.0.0.1:8000/accounts/register/`
  * Method: `GET`
  * Parameter: `csrftoken`
  * Attack: ``
  * Evidence: `csrftoken`
  * Other Info: `cookie:csrftoken`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/`
  * Method: `GET`
  * Parameter: `csrftoken`
  * Attack: ``
  * Evidence: `csrftoken`
  * Other Info: `cookie:csrftoken`
* URL: http://127.0.0.1:8000/accounts/register/
  * Node Name: `http://127.0.0.1:8000/accounts/register/ ()(csrfmiddlewaretoken,password1,password2,username)`
  * Method: `POST`
  * Parameter: `csrftoken`
  * Attack: ``
  * Evidence: `csrftoken`
  * Other Info: `cookie:csrftoken`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `csrftoken`
  * Attack: ``
  * Evidence: `csrftoken`
  * Other Info: `cookie:csrftoken`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `csrftoken`
  * Attack: ``
  * Evidence: `csrftoken`
  * Other Info: `cookie:csrftoken`


Instances: 6

### Solution

This is an informational alert rather than a vulnerability and so there is nothing to fix.

### Reference


* [ https://www.zaproxy.org/docs/desktop/addons/authentication-helper/session-mgmt-id/ ](https://www.zaproxy.org/docs/desktop/addons/authentication-helper/session-mgmt-id/)



#### Source ID: 3

### [ User Agent Fuzzer ](https://www.zaproxy.org/docs/alerts/10104/)



##### Informational (Medium)

### Description

Check for differences in response based on fuzzed User Agent (eg. mobile sites, access as a Search Engine Crawler). Compares the response statuscode and the hashcode of the response body with the original response.

* URL: http://127.0.0.1:8000/accounts/login/
  * Node Name: `http://127.0.0.1:8000/accounts/login/`
  * Method: `GET`
  * Parameter: `Header User-Agent`
  * Attack: `Mozilla/4.0 (compatible; MSIE 8.0; Windows NT 6.1)`
  * Evidence: ``
  * Other Info: ``
* URL: http://127.0.0.1:8000/accounts/register/
  * Node Name: `http://127.0.0.1:8000/accounts/register/`
  * Method: `GET`
  * Parameter: `Header User-Agent`
  * Attack: `Mozilla/4.0 (compatible; MSIE 6.0; Windows NT 5.1)`
  * Evidence: ``
  * Other Info: ``
* URL: http://127.0.0.1:8000/accounts/register/
  * Node Name: `http://127.0.0.1:8000/accounts/register/`
  * Method: `GET`
  * Parameter: `Header User-Agent`
  * Attack: `Mozilla/5.0 (Windows NT 10.0; Trident/7.0; rv:11.0) like Gecko`
  * Evidence: ``
  * Other Info: ``
* URL: http://127.0.0.1:8000/accounts/register/
  * Node Name: `http://127.0.0.1:8000/accounts/register/`
  * Method: `GET`
  * Parameter: `Header User-Agent`
  * Attack: `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/75.0.3739.0 Safari/537.36 Edg/75.0.109.0`
  * Evidence: ``
  * Other Info: ``
* URL: http://127.0.0.1:8000/accounts/register/
  * Node Name: `http://127.0.0.1:8000/accounts/register/`
  * Method: `GET`
  * Parameter: `Header User-Agent`
  * Attack: `Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)`
  * Evidence: ``
  * Other Info: ``

Instances: Systemic


### Solution



### Reference


* [ https://owasp.org/www-project-web-security-testing-guide/ ](https://owasp.org/www-project-web-security-testing-guide/)



#### Source ID: 1

### [ User Controllable HTML Element Attribute (Potential XSS) ](https://www.zaproxy.org/docs/alerts/10031/)



##### Informational (Low)

### Description

This check looks at user-supplied input in query string parameters and POST data to identify where certain HTML attribute values might be controlled. This provides hot-spot detection for XSS (cross-site scripting) that will require further review by a security analyst to determine exploitability.

* URL: http://127.0.0.1:8000/opportunities/%3Fdirection=ZAP&q=ZAP&state=Oklahoma
  * Node Name: `http://127.0.0.1:8000/opportunities/ (direction,q,state)`
  * Method: `GET`
  * Parameter: `direction`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/opportunities/?direction=ZAP&q=ZAP&state=Oklahoma

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
direction=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/opportunities/%3Fdirection=ZAP&q=ZAP&state=Oklahoma
  * Node Name: `http://127.0.0.1:8000/opportunities/ (direction,q,state)`
  * Method: `GET`
  * Parameter: `q`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/opportunities/?direction=ZAP&q=ZAP&state=Oklahoma

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
q=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/
  * Node Name: `http://127.0.0.1:8000/accounts/register/ ()(csrfmiddlewaretoken,password1,password2,username)`
  * Method: `POST`
  * Parameter: `password1`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
password1=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/
  * Node Name: `http://127.0.0.1:8000/accounts/register/ ()(csrfmiddlewaretoken,password1,password2,username)`
  * Method: `POST`
  * Parameter: `password2`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
password2=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/
  * Node Name: `http://127.0.0.1:8000/accounts/register/ ()(csrfmiddlewaretoken,password1,password2,username)`
  * Method: `POST`
  * Parameter: `username`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
username=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `mode`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
mode=existing

The user-controlled value was:
existing`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `new_lab-department`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
new_lab-department=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `new_lab-direction`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
new_lab-direction=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `new_lab-name`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
new_lab-name=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `new_lab-public_email`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
new_lab-public_email=foo-bar@example.com

The user-controlled value was:
foo-bar@example.com`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `password1`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
password1=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `password2`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
password2=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `profile-department`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
profile-department=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `profile-direction`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
profile-direction=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `profile-name`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
profile-name=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `profile-public_email`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
profile-public_email=foo-bar@example.com

The user-controlled value was:
foo-bar@example.com`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `profile-title`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
profile-title=ZAP

The user-controlled value was:
zap`
* URL: http://127.0.0.1:8000/accounts/register/advisor/
  * Node Name: `http://127.0.0.1:8000/accounts/register/advisor/ ()(csrfmiddlewaretoken,lab,mode,new_lab-department,new_lab-description,new_lab-direction,new_lab-name,new_lab-public_email,password1,password2,profile-bio,profile-department,profile-direction,profile-name,profile-public_email,profile-title,username)`
  * Method: `POST`
  * Parameter: `username`
  * Attack: ``
  * Evidence: ``
  * Other Info: `User-controlled HTML attribute values were found. Try injecting special characters to see if XSS might be possible. The page at the following URL:

http://127.0.0.1:8000/accounts/register/advisor/

appears to include user input in:
a(n) [input] tag [value] attribute

The user input found was:
username=ZAP

The user-controlled value was:
zap`


Instances: 18

### Solution

Validate all input and sanitize output it before writing to any HTML attributes.

### Reference


* [ https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html ](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)


#### CWE Id: [ 20 ](https://cwe.mitre.org/data/definitions/20.html)


#### WASC Id: 20

#### Source ID: 3


