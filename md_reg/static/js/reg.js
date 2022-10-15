$(function () {
    $('#id_proprio_mandat').on('change', function () {
        url = $(window).host
        var value = $(this).val();
        $.ajax({
            url: "/XXL-IMMO/md_reg/mandat/get_adress_prorio/",
            type: 'GET',
            dataType: 'json',
            data: {'proprio':value}, // added data type
            success: function(res) {
                $('#id_adress_mandat').val(res.data);
                console.log(res)
            }
        });
        
    });
})