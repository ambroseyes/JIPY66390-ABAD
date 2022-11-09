$(document).ready(function() {
    $(window).scroll(function() {
        if (this.scrollY > 55) {
            $("#nav-id").addClass("nav_sticky");
        } else if (this.scrollY < 55) {
            $("#nav-id").removeClass("nav_sticky");
        }
    });

    $('#openBtn').click(function() {
        $('.sidenav').toggleClass('active-sidebar');
    });

});