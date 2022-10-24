window.onload=myfunction();
function myfunction()
{
   $("input").removeAttr("required");
   $("select").removeAttr("required");
   $("textarea").removeAttr("required");
}