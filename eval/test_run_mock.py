from eval import run_mock


def test_mock_eval_does_not_need_network(capsys) -> None:
    run_mock.main()
    output = capsys.readouterr().out
    assert '"provider_calls": 0' in output
