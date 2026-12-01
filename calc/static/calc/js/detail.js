  $('#add').on('show.bs.modal', function (event) {
    var button = $(event.relatedTarget) // Button that triggered the modal
    var url = button.data('url') // Extract info from data-* attributes
    // If necessary, you could initiate an AJAX request here (and then do the updating in a callback).
    // Update the modal's content. We'll use jQuery here, but you could use a data binding library or other methods instead.
    var modal = $(this)
    modal.find('#modal-form').attr('action', url)
    if (button.data('name') != 'Deceased') {
      $('#estate-form-group').css('display','none');
      $('#sex-form-group').css('display','none');
    }
    else {
      $('#estate-form-group').css('display','block');
      $('#sex-form-group').css('display','block');
    }
    if (button.data('name') != 'Daughter' && button.data('name') != 'Son'  ){
      $('#mother-form-group').css('display','none');
    }
    else {
      $('#mother-form-group').css('display','block');
    }
  })
