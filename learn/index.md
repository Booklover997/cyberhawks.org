---
layout: default
title: Resources
---
<div class="content" markdown="1">
# Resources
Through participating in competitions, we've identified
where cybersecurity education is sometimes lacking, and
designed some training tracks to fill in those gaps.

More to come.

<ul>
{% for resource in site.resources %}
  <li><a class="underline" href="{{ resource.url }}">{{ resource.title }}</a></li>
{% endfor %}
</ul>
</div>